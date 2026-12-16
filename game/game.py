"""Game state and rules. Drawing is kept apart from the logic in update()."""
import random

import pygame

from game import settings as s
from game.entities import Car, Vehicle, collides, lane_center
from game.road import Road

PLAYING = "playing"
GAME_OVER = "game_over"


class Game:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.best = 0
        self.reset()

    def reset(self):
        self.state = PLAYING
        self.speed = s.START_SPEED
        self.dist = 0.0          # distance the player has driven (pixels)
        self.score = 0.0
        self.road = Road()
        self.player = Car(lane_center(s.LANES // 2), s.PLAYER_Y, s.PLAYER_COLOR)
        self.traffic = []
        self.spawn_timer = 0.0
        self.hands_lost = False
        self.steer = 0.0
        self._populate()

    def _populate(self):
        """Start with a few cars already on the road ahead."""
        for gap in (220, 440, 660, 880):
            self._spawn(self.dist + gap)

    def update(self, dt, steer=0.0, throttle=0.0, hands_lost=False):
        """Advance the game by dt seconds.

        steer is -1 (left) .. 1 (right). throttle is -1 (brake) .. 1 (drive).
        hands_lost makes the car slow down on its own.
        """
        if self.state != PLAYING:
            return
        self.hands_lost = hands_lost
        self.steer = steer
        self._update_speed(dt, throttle, hands_lost)
        self._steer(dt, steer)

        distance = self.speed * dt
        self.dist += distance
        self.road.update(distance)
        self.score += distance * s.SCORE_FACTOR
        self._update_traffic(dt)

        for vehicle in self.traffic:
            if collides(self.player, vehicle):
                self.state = GAME_OVER
                self.best = max(self.best, int(self.score))
                break

    def _update_speed(self, dt, throttle, hands_lost):
        if hands_lost:
            self.speed -= s.LOST_DECEL * dt
        elif throttle > 0:
            self.speed += s.ACCELERATION * throttle * dt
        elif throttle < 0:
            self.speed += s.BRAKE_POWER * throttle * dt
        else:
            self.speed -= s.FRICTION * dt
        self.speed = max(0.0, min(s.MAX_SPEED, self.speed))

    def _steer(self, dt, steer):
        # Cars barely turn when standing still.
        grip = min(1.0, self.speed / 150.0)
        self.player.x += steer * s.LATERAL_SPEED * grip * dt
        half = s.CAR_WIDTH / 2 + 4
        self.player.x = max(s.ROAD_LEFT + half, min(s.ROAD_RIGHT - half, self.player.x))

    # --- traffic -------------------------------------------------------------

    def screen_y(self, vehicle):
        """Where a vehicle is drawn: its gap to the player, so all is relative to us."""
        return s.PLAYER_Y - (vehicle.dist - self.dist)

    def _update_traffic(self, dt):
        for vehicle in self.traffic:
            vehicle.dist += vehicle.speed * dt
        self._keep_lane_gaps()

        for vehicle in self.traffic:
            vehicle.y = self.screen_y(vehicle)
            if not vehicle.passed and vehicle.y > s.PLAYER_Y + s.CAR_HEIGHT:
                vehicle.passed = True
                self.score += s.OVERTAKE_BONUS
        self.traffic = [
            v for v in self.traffic
            if v.y < s.PLAY_HEIGHT + 2 * s.CAR_HEIGHT and v.dist - self.dist < s.FAR_AHEAD
        ]

        self.spawn_timer += dt
        if self.spawn_timer >= s.SPAWN_INTERVAL:
            self.spawn_timer = 0.0
            ahead = sum(1 for v in self.traffic if 0 < v.dist - self.dist < s.SPAWN_RANGE)
            if ahead < s.TRAFFIC_TARGET:
                self._spawn(self.dist + s.PLAYER_Y + s.CAR_HEIGHT)

    def _keep_lane_gaps(self):
        """Traffic does not drive through itself: a fast car slows behind a slow one."""
        for lane in range(s.LANES):
            cars = sorted((v for v in self.traffic if v.lane == lane), key=lambda v: v.dist)
            for follower, leader in zip(cars, cars[1:]):
                if leader.dist - follower.dist < s.LANE_GAP:
                    follower.dist = leader.dist - s.LANE_GAP
                    follower.speed = min(follower.speed, leader.speed)

    def _spawn(self, dist):
        """Add a vehicle at road position `dist` in a free lane (if there is one)."""
        free = [
            lane for lane in range(s.LANES)
            if all(abs(v.dist - dist) > s.LANE_GAP * 1.5 for v in self.traffic if v.lane == lane)
        ]
        if len(free) <= 1:
            return  # never fill the whole road: always leave a way through
        lane = self.rng.choice(free)
        speed = self.rng.uniform(s.TRAFFIC_MIN_SPEED, s.TRAFFIC_MAX_SPEED)
        vehicle = Vehicle(lane, dist, speed, self.rng.choice(s.OBSTACLE_COLORS))
        vehicle.y = self.screen_y(vehicle)
        self.traffic.append(vehicle)

    @property
    def distance_m(self):
        return self.dist * s.METERS_PER_PIXEL

    @property
    def speed_kmh(self):
        return int(self.speed * s.SPEED_DISPLAY_FACTOR)

    def draw(self, surface, font, big_font):
        self.road.draw(surface)
        for vehicle in self.traffic:
            vehicle.draw(surface)
        self.player.draw(surface, tilt=self.steer * 18)
        self._draw_hud(surface, font)
        if self.hands_lost and self.state == PLAYING:
            self._center_text(surface, big_font, "Hands lost", (255, 90, 90), 280)
            self._center_text(surface, font, "Place both hands in view", (255, 200, 200), 330)
        if self.state == GAME_OVER:
            self._draw_game_over(surface, font, big_font)

    def _draw_hud(self, surface, font):
        panel = pygame.Surface((170, 74), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 140))
        surface.blit(panel, (10, 10))
        surface.blit(font.render(f"Score  {int(self.score)}", True, (255, 255, 255)), (20, 16))
        surface.blit(font.render(f"Speed  {self.speed_kmh} km/h", True, (255, 255, 255)), (20, 40))
        surface.blit(font.render(f"Best  {self.best}", True, (200, 200, 200)), (20, 62))

    def _center_text(self, surface, font, text, color, y):
        img = font.render(text, True, color)
        surface.blit(img, img.get_rect(center=(s.WIDTH // 2, y)))

    def _draw_game_over(self, surface, font, big_font):
        shade = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 150))
        surface.blit(shade, (0, 0))
        self._center_text(surface, big_font, "GAME OVER", (255, 80, 80), s.HEIGHT // 2 - 40)
        self._center_text(surface, font, f"Score: {int(self.score)}", (255, 255, 255),
                          s.HEIGHT // 2 + 10)
        self._center_text(surface, font, "Press R or Enter to restart", (220, 220, 220),
                          s.HEIGHT // 2 + 45)
