"""Simple drawn illustrations for the How to play screen (no image files needed)."""

from __future__ import annotations

import math

import pygame

from virtual_steering.datatypes import Color, Point
from virtual_steering.game import theme
from virtual_steering.game.hud import draw_wheel

SKIN = (236, 190, 150)
SKIN_SHADE = (200, 150, 112)
OUTLINE = (90, 60, 40)


def draw_fist(surface: pygame.Surface, center: tuple[float, float], size: float) -> None:
    """A closed hand seen from the front. size is the palm width."""
    cx, cy = center
    w, h = size, size * 0.9
    palm = pygame.Rect(0, 0, w, h)
    palm.center = (int(cx), int(cy))
    pygame.draw.rect(surface, SKIN, palm, border_radius=int(w * 0.3))
    pygame.draw.rect(surface, OUTLINE, palm, 2, border_radius=int(w * 0.3))
    for i in range(4):  # knuckles
        kx = palm.left + w * (0.16 + 0.226 * i)
        pygame.draw.circle(surface, SKIN_SHADE, (kx, palm.top + h * 0.2), w * 0.11)
        pygame.draw.circle(surface, OUTLINE, (kx, palm.top + h * 0.2), w * 0.11, 1)
    thumb = pygame.Rect(0, 0, w * 0.26, h * 0.42)
    thumb.center = (int(palm.left + w * 0.12), int(cy + h * 0.1))
    pygame.draw.rect(surface, SKIN, thumb, border_radius=int(w * 0.12))
    pygame.draw.rect(surface, OUTLINE, thumb, 2, border_radius=int(w * 0.12))


def draw_open_hand(surface: pygame.Surface, center: tuple[float, float], size: float) -> None:
    """An open palm facing the viewer."""
    cx, cy = center
    w = size
    palm = pygame.Rect(0, 0, w, w * 0.8)
    palm.center = (int(cx), int(cy + w * 0.2))
    for i, length in enumerate((0.62, 0.78, 0.82, 0.74, 0.56)):
        fw = w * 0.17
        finger = pygame.Rect(0, 0, fw, w * length)
        finger.midbottom = (int(palm.left + w * (0.1 + 0.2 * i)), int(palm.top + w * 0.2))
        if i == 0:  # thumb sits lower and leans out
            finger = pygame.Rect(0, 0, fw, w * 0.5)
            finger.midbottom = (int(palm.left - w * 0.02), palm.centery)
        pygame.draw.rect(surface, SKIN, finger, border_radius=int(fw / 2))
        pygame.draw.rect(surface, OUTLINE, finger, 2, border_radius=int(fw / 2))
    pygame.draw.rect(surface, SKIN, palm, border_radius=int(w * 0.25))
    pygame.draw.rect(surface, OUTLINE, palm, 2, border_radius=int(w * 0.25))


def draw_arrow(
    surface: pygame.Surface, start: Point, end: Point, color: Color, width: int = 5
) -> None:
    """Draw an arrow from `start` to `end`."""
    pygame.draw.line(surface, color, start, end, width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    for side in (-0.5, 0.5):
        tip = (end[0] - 14 * math.cos(angle + side), end[1] - 14 * math.sin(angle + side))
        pygame.draw.line(surface, color, end, tip, width)


def hold_wheel(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Illustration: hold the wheel with both hands."""
    center = rect.center
    draw_wheel(surface, center, min(rect.width, rect.height) * 0.36, 0)
    r = min(rect.width, rect.height) * 0.36
    draw_fist(surface, (center[0] - r, center[1]), 34)
    draw_fist(surface, (center[0] + r, center[1]), 34)


def steer(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Illustration: turn the wheel to steer."""
    left = pygame.Rect(rect.x, rect.y, rect.width // 2, rect.height)
    right = pygame.Rect(rect.centerx, rect.y, rect.width // 2, rect.height)
    r = rect.width * 0.17
    draw_wheel(surface, left.center, r, -35)
    draw_wheel(surface, right.center, r, 35)
    y = rect.bottom - 14
    draw_arrow(surface, (left.centerx + 24, y), (left.centerx - 24, y), theme.INFO)
    draw_arrow(surface, (right.centerx - 24, y), (right.centerx + 24, y), theme.INFO)


def throttle(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Two fists at a neutral line: up for faster, down for slower."""
    c = rect.center
    draw_fist(surface, (c[0] - 70, c[1]), 44)
    draw_fist(surface, (c[0] - 10, c[1]), 44)
    x = rect.right - 46
    pygame.draw.line(surface, theme.TEXT_DIM, (c[0] - 98, c[1]), (x + 24, c[1]), 2)
    draw_arrow(surface, (x, c[1] - 6), (x, rect.top + 8), theme.GOOD, 6)
    draw_arrow(surface, (x, c[1] + 6), (x, rect.bottom - 8), theme.WARN, 6)


def brake(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Illustration: open a hand to brake."""
    c = rect.center
    draw_open_hand(surface, (c[0] - 4, c[1] - 6), 60)
    badge = (rect.right - 34, rect.top + 30)
    pygame.draw.circle(surface, theme.BAD, badge, 22)
    pygame.draw.rect(
        surface, (255, 255, 255), (badge[0] - 9, badge[1] - 9, 18, 18), border_radius=3
    )


def stay_in_view(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Illustration: keep both hands in the picture."""
    frame = rect.inflate(-30, -16)
    pygame.draw.rect(surface, (24, 28, 40), frame, border_radius=10)
    pygame.draw.rect(surface, theme.TEXT_DIM, frame, 3, border_radius=10)
    draw_fist(surface, (frame.centerx - 36, frame.centery), 36)
    draw_fist(surface, (frame.centerx + 36, frame.centery), 36)
    pygame.draw.circle(surface, theme.BAD, (frame.right - 14, frame.top + 14), 5)


def distance(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Illustration: sit about an arm's length from the camera."""
    cam = pygame.Rect(0, 0, 44, 30)
    cam.midleft = (rect.left + 16, rect.centery)
    pygame.draw.rect(surface, theme.TEXT_DIM, cam, border_radius=6)
    pygame.draw.circle(surface, (24, 28, 40), cam.center, 9)
    pygame.draw.polygon(
        surface,
        theme.TEXT_DIM,
        [
            (cam.right, cam.centery - 6),
            (cam.right + 12, cam.centery - 12),
            (cam.right + 12, cam.centery + 12),
            (cam.right, cam.centery + 6),
        ],
    )
    draw_arrow(
        surface, (cam.right + 20, rect.centery), (rect.right - 70, rect.centery), theme.INFO, 3
    )
    draw_arrow(
        surface, (rect.right - 70, rect.centery), (cam.right + 20, rect.centery), theme.INFO, 3
    )
    draw_fist(surface, (rect.right - 38, rect.centery), 40)


def lighting(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Illustration: light the room from the front."""
    c = (rect.centerx, rect.centery - 6)
    pygame.draw.circle(surface, theme.ACCENT, c, 20)
    for i in range(8):
        a = math.radians(i * 45)
        pygame.draw.line(
            surface,
            theme.ACCENT,
            (c[0] + 28 * math.cos(a), c[1] + 28 * math.sin(a)),
            (c[0] + 42 * math.cos(a), c[1] + 42 * math.sin(a)),
            4,
        )


def keyboard(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Illustration: the keyboard controls."""
    c = rect.center
    keys = {"up": (0, -26), "left": (-34, 8), "down": (0, 8), "right": (34, 8)}
    for name, (dx, dy) in keys.items():
        key = pygame.Rect(0, 0, 30, 30)
        key.center = (c[0] + dx, c[1] + dy)
        pygame.draw.rect(surface, (60, 66, 92), key, border_radius=6)
        pygame.draw.rect(surface, theme.TEXT_DIM, key, 2, border_radius=6)
        points = {
            "up": [(0, -6), (-6, 5), (6, 5)],
            "down": [(0, 6), (-6, -5), (6, -5)],
            "left": [(-6, 0), (5, -6), (5, 6)],
            "right": [(6, 0), (-5, -6), (-5, 6)],
        }[name]
        pygame.draw.polygon(
            surface, theme.TEXT, [(key.centerx + x, key.centery + y) for x, y in points]
        )
