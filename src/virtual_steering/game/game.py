"""Game state and rules. Drawing is kept apart from the logic in update()."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

import pygame

from virtual_steering.game import difficulty as modes
from virtual_steering.game import physics
from virtual_steering.game import settings as s
from virtual_steering.game.entities import Car, Vehicle, collides, lane_center
from virtual_steering.game.road3d import Road3D
from virtual_steering.steering.throttle import is_braking

if TYPE_CHECKING:
    from virtual_steering.datatypes import Color

PLAYING = "playing"
GAME_OVER = "game_over"


class Game:
    """The rules of a race: speed, traffic, collisions and score."""

    def __init__(
        self, rng: random.Random | None = None, difficulty: modes.Difficulty = modes.NORMAL
    ) -> None:
        self.rng = rng or random.Random()
        self.difficulty = difficulty
        self.best = 0
        self.reset()

    def reset(self) -> None:
        """Start a new race (the best score is kept)."""
        self.state = PLAYING
        self.speed = s.START_SPEED
        self.elapsed = 0.0  # seconds of racing, which drives the difficulty ramp
        self.dist = 0.0  # distance the player has driven (pixels)
        self.score = 0.0
        self.road = Road3D()
        self.throttle = 0.0
        self.pedal = 0.0  # how far the engine pedal is pressed, 0..1
        self.player = Car(lane_center(s.LANES // 2), s.PLAYER_Y, s.PLAYER_COLOR)
        self.traffic: list[Vehicle] = []
        self.spawn_timer = 0.0
        self.hands_lost = False
        self.steer = 0.0
        self.new_best = False
        self.passes: list[float] = (
            []
        )  # cars that just went past this frame: how loud their whoosh is
        self._populate()

    def _populate(self) -> None:
        """Start with a few cars already on the road ahead."""
        for gap in range(220, int(s.SPAWN_RANGE), 220):
            self._spawn(self.dist + gap)

    def update(
        self, dt: float, steer: float = 0.0, throttle: float = 0.0, hands_lost: bool = False
    ) -> None:
        """Advance the game by dt seconds.

        steer is -1 (left) .. 1 (right). throttle is -1 (brake), 0 (hold the speed) .. 1 (full
        throttle); values between -1 and 0 slow the car down gently.
        hands_lost makes the car slow down on its own.
        """
        self.passes = []
        if self.state != PLAYING:
            return
        self.elapsed += dt
        self.hands_lost = hands_lost
        self.steer = steer
        self.throttle = throttle
        self._update_speed(dt, throttle, hands_lost)
        self._steer(dt, steer)

        distance = self.speed * dt
        self.dist += distance
        self.score += distance * s.SCORE_FACTOR
        self._update_traffic(dt)

        for vehicle in self.traffic:
            if collides(self.player, vehicle):
                self.state = GAME_OVER
                self.new_best = int(self.score) > self.best
                self.best = max(self.best, int(self.score))
                break

    @property
    def strength(self) -> float:
        """Share of the difficulty's full strength right now (it grows during a race)."""
        return modes.strength(self.difficulty, self.elapsed)

    @property
    def level(self) -> int:
        """The difficulty level reached so far in this race."""
        return modes.level(self.difficulty, self.elapsed)

    @property
    def max_speed(self) -> float:
        """Top speed right now; it rises during a race."""
        return self.difficulty.max_speed * self.strength

    @property
    def traffic_target(self) -> int:
        """How many cars should be on the road right now."""
        return max(3, round(self.difficulty.traffic * (0.5 + 0.5 * self.strength)))

    @property
    def speed_ratio(self) -> float:
        """Speed as a share of the current top speed, 0..1."""
        return self.speed / self.max_speed

    def _update_speed(self, dt: float, throttle: float, hands_lost: bool) -> None:
        ratio = self.speed_ratio
        if hands_lost or is_braking(throttle):
            self.pedal = 0.0
        else:
            self.pedal = physics.pedal_for(throttle, ratio)
        change = physics.acceleration(ratio, self.pedal)
        if hands_lost:
            change -= s.LOST_DECEL
        elif is_braking(throttle):
            change -= s.BRAKE_DECEL
        ratio = max(0.0, min(1.0, ratio + change * dt))
        self.speed = ratio * self.max_speed

    def _steer(self, dt: float, steer: float) -> None:
        # Cars barely turn when standing still.
        grip = min(1.0, self.speed / 150.0)
        self.player.x += steer * s.LATERAL_SPEED * grip * dt
        half = s.CAR_WIDTH / 2 + 4
        self.player.x = max(s.ROAD_LEFT + half, min(s.ROAD_RIGHT - half, self.player.x))

    def screen_y(self, vehicle: Vehicle) -> float:
        """Where a vehicle is drawn: its gap to the player, so all is relative to us."""
        return s.PLAYER_Y - (vehicle.dist - self.dist)

    def _update_traffic(self, dt: float) -> None:
        for vehicle in self.traffic:
            vehicle.dist += vehicle.speed * dt
        self._keep_lane_gaps()

        for vehicle in self.traffic:
            vehicle.y = self.screen_y(vehicle)
            if not vehicle.whooshed and abs(vehicle.dist - self.dist) < s.CAR_HEIGHT * 0.6:
                vehicle.whooshed = True
                self._note_pass(vehicle)
            if not vehicle.passed and vehicle.y > s.PLAYER_Y + s.CAR_HEIGHT:
                vehicle.passed = True
                self.score += s.OVERTAKE_BONUS
        self.traffic = [
            v
            for v in self.traffic
            if v.y < s.PLAY_HEIGHT + 2 * s.CAR_HEIGHT and v.dist - self.dist < s.FAR_AHEAD
        ]

        self.spawn_timer += dt
        if self.spawn_timer >= s.SPAWN_INTERVAL:
            self.spawn_timer = 0.0
            ahead = sum(1 for v in self.traffic if 0 < v.dist - self.dist < s.SPAWN_RANGE)
            if ahead < self.traffic_target:
                self._spawn(self.dist + s.SPAWN_DISTANCE)

    def _note_pass(self, vehicle: Vehicle) -> None:
        """Remember a car going by in a nearby lane, so the game can play a whoosh."""
        gap = abs(vehicle.x - self.player.x) / s.LANE_WIDTH
        if gap > 2.3:
            return
        speed = abs(self.speed - vehicle.speed) / (0.5 * self.max_speed)
        self.passes.append(min(1.0, 0.25 + speed) * (1.0 if gap < 1.4 else 0.6))

    def _keep_lane_gaps(self) -> None:
        """Traffic does not drive through itself: a fast car slows behind a slow one."""
        for lane in range(s.LANES):
            cars = sorted((v for v in self.traffic if v.lane == lane), key=lambda v: v.dist)
            for follower, leader in zip(cars, cars[1:]):
                if leader.dist - follower.dist < s.LANE_GAP:
                    follower.dist = leader.dist - s.LANE_GAP
                    follower.speed = min(follower.speed, leader.speed)

    def _spawn(self, dist: float) -> None:
        """Add a vehicle at road position `dist` in a free lane (if there is one)."""
        free = [
            lane
            for lane in range(s.LANES)
            if all(abs(v.dist - dist) > s.LANE_GAP * 1.5 for v in self.traffic if v.lane == lane)
        ]
        if len(free) <= 1:
            return  # never fill the whole road: always leave a way through
        lane = self.rng.choice(free)
        pace = self.max_speed / s.MAX_SPEED
        speed = self.rng.uniform(s.TRAFFIC_MIN_SPEED, s.TRAFFIC_MAX_SPEED) * pace
        vehicle = Vehicle(lane, dist, speed, self.rng.choice(s.OBSTACLE_COLORS))
        vehicle.y = self.screen_y(vehicle)
        self.traffic.append(vehicle)

    @property
    def distance_m(self) -> float:
        """Distance driven, in metres."""
        return self.dist * s.METERS_PER_PIXEL

    @property
    def speed_kmh(self) -> int:
        """Speed as shown on the HUD."""
        return int(self.speed * s.SPEED_DISPLAY_FACTOR)

    def draw(
        self, surface: pygame.Surface, font: pygame.font.Font, big_font: pygame.font.Font
    ) -> None:
        """Draw the road, traffic, car and HUD text."""
        self.road.draw(surface, self)
        if self.hands_lost and self.state == PLAYING:
            self._center_text(surface, big_font, "Hands lost", (255, 90, 90), 385)
            self._center_text(surface, font, "Place both hands in view", (255, 200, 200), 430)

    def _center_text(
        self, surface: pygame.Surface, font: pygame.font.Font, text: str, color: Color, y: float
    ) -> None:
        img = font.render(text, True, color)
        surface.blit(img, img.get_rect(center=(s.WIDTH // 2, y)))
