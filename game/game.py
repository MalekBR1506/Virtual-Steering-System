"""Game state and rules. Drawing is kept apart from the logic in update()."""
import random

import pygame

from game import settings as s
from game.entities import Car, collides, lane_center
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
        self.score = 0.0
        self.road = Road()
        self.player = Car(lane_center(s.LANES // 2), s.PLAYER_Y, s.PLAYER_COLOR)
        self.obstacles = []
        self.spawn_progress = s.SPAWN_DISTANCE * 0.5
        self.hands_lost = False
        self.steer = 0.0

    def update(self, dt, steer=0.0, throttle=0.0, hands_lost=False):
        """Advance the game by dt seconds.

        steer is -1 (left) .. 1 (right). throttle is -1 (brake) .. 1 (accelerate).
        hands_lost makes the car slow down on its own.
        """
        if self.state != PLAYING:
            return
        self.hands_lost = hands_lost
        self.steer = steer
        self._update_speed(dt, throttle, hands_lost)
        self._steer(dt, steer)

        distance = self.speed * dt
        self.road.update(distance)
        self.score += distance * s.SCORE_FACTOR
        self._update_obstacles(dt, distance)

        for obstacle in self.obstacles:
            if collides(self.player, obstacle):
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

    def _update_obstacles(self, dt, distance):
        # Obstacles are slower cars: they approach at the speed difference.
        relative = max(self.speed - s.OBSTACLE_SPEED, 0.0) * dt
        for obstacle in self.obstacles:
            obstacle.y += relative
        self.obstacles = [o for o in self.obstacles if o.y < s.HEIGHT + s.CAR_HEIGHT]

        self.spawn_progress += distance
        if self.spawn_progress >= s.SPAWN_DISTANCE:
            self.spawn_progress = 0.0
            self._spawn()

    def _spawn(self):
        lane = self.rng.randrange(s.LANES)
        color = self.rng.choice(s.OBSTACLE_COLORS)
        self.obstacles.append(Car(lane_center(lane), -s.CAR_HEIGHT, color))
        # Sometimes add a second car, but always leave one lane free.
        if self.rng.random() < 0.4 and s.LANES > 2:
            other = self.rng.choice([n for n in range(s.LANES) if n != lane])
            self.obstacles.append(Car(lane_center(other), -s.CAR_HEIGHT, color))

    @property
    def speed_kmh(self):
        return int(self.speed * s.SPEED_DISPLAY_FACTOR)

    def draw(self, surface, font, big_font):
        self.road.draw(surface)
        for obstacle in self.obstacles:
            obstacle.draw(surface)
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
