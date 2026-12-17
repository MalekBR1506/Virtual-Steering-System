"""Cars on the road."""

from __future__ import annotations

import pygame
from pygame.rect import Rect

from virtual_steering.game import settings as s


class Car:
    """A car with a centre x position and a top y position."""

    def __init__(self, x: float, y: float, color: tuple[int, int, int]) -> None:
        self.x = x
        self.y = y
        self.color = color

    @property
    def rect(self) -> Rect:
        """The car's rectangle on screen."""
        return pygame.Rect(int(self.x - s.CAR_WIDTH / 2), int(self.y), s.CAR_WIDTH, s.CAR_HEIGHT)

    def draw(self, surface: pygame.Surface, tilt: float = 0.0) -> None:
        """Draw the car; tilt is a rotation in degrees (positive turns right)."""
        if tilt:
            body = pygame.Surface((s.CAR_WIDTH, s.CAR_HEIGHT), pygame.SRCALPHA)
            self._paint(body, body.get_rect())
            body = pygame.transform.rotate(body, -tilt)
            surface.blit(body, body.get_rect(center=self.rect.center))
        else:
            self._paint(surface, self.rect)

    def _paint(self, surface: pygame.Surface, r: pygame.Rect) -> None:
        pygame.draw.rect(surface, self.color, r, border_radius=10)
        windshield = pygame.Rect(r.x + 7, r.y + 16, r.width - 14, 18)
        pygame.draw.rect(surface, (30, 35, 50), windshield, border_radius=4)
        rear = pygame.Rect(r.x + 9, r.y + r.height - 22, r.width - 18, 12)
        pygame.draw.rect(surface, (30, 35, 50), rear, border_radius=4)


def lane_center(lane: int) -> float:
    """X position of the centre of a lane (0 is leftmost)."""
    return s.ROAD_LEFT + s.LANE_WIDTH * lane + s.LANE_WIDTH / 2


def collides(a: Car, b: Car | Vehicle, margin: int = 6) -> bool:
    """True if two cars overlap, ignoring a small margin around the edges."""
    return a.rect.inflate(-margin, -margin).colliderect(b.rect.inflate(-margin, -margin))


class Vehicle(Car):
    """A traffic car with its own speed.

    `dist` is its position along the road in the same units as the player's
    distance, so the on-screen y is simply the gap to the player.
    """

    def __init__(
        self, lane: int, dist: int | float, speed: int | float, color: tuple[int, int, int]
    ) -> None:
        super().__init__(lane_center(lane), 0, color)
        self.lane = lane
        self.dist = dist
        self.speed = speed
        self.passed = False  # True once the player has overtaken it
        self.whooshed = False  # True once it has gone past the player (for the sound)
