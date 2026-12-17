"""Webcam preview drawn in a corner of the game window, with the framing guide."""

from __future__ import annotations

import pygame
from numpy import ndarray
from pygame.font import Font
from pygame.rect import Rect
from pygame.surface import Surface

from virtual_steering.game import settings as s
from virtual_steering.game import theme
from virtual_steering.tracking import framing
from virtual_steering.tracking.framing import Framing

# Preview widths, switched with the C key: a third of the window, then half, then small.
PREVIEW_WIDTHS = [320, 480, 240]


def draw_preview(surface: Surface, rgb_frame: ndarray | None, margin: int = 10) -> Rect | None:
    """Draw an RGB numpy frame (height x width x 3) in the top-right corner.

    The picture keeps the camera's own proportions. Returns the rectangle it fills.
    """
    if rgb_frame is None:
        return None
    h, w = rgb_frame.shape[:2]
    # pygame surfaces from arrays are indexed (x, y), so swap the axes.
    image = pygame.surfarray.make_surface(rgb_frame.swapaxes(0, 1))
    pos = (s.WIDTH - w - margin, margin)
    surface.blit(image, pos)
    rect = pygame.Rect(*pos, w, h)
    pygame.draw.rect(surface, (255, 255, 255), rect, 2)
    return rect


def status_color(current: Framing) -> tuple[int, int, int]:
    """Green when the framing is good, red for a warning, yellow otherwise."""
    if current.good:
        return theme.GOOD
    return theme.BAD if current.warning else theme.WARN


def draw_status(
    surface: Surface, font: Font, current: Framing, anchor: tuple[int, int], align: str = "topright"
) -> Rect:
    """A one-line pill: a tick for 'Good position', a warning sign for 'Move back'."""
    text = font.render(current.message, True, status_color(current))
    icon = 22
    pill = pygame.Rect(0, 0, text.get_width() + icon + 24, text.get_height() + 10)
    setattr(pill, align, anchor)
    layer = pygame.Surface(pill.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, (12, 14, 22, 190), layer.get_rect(), border_radius=10)
    surface.blit(layer, pill.topleft)
    color = status_color(current)
    cx, cy = pill.x + 8 + icon // 2, pill.centery
    if current.good:
        pygame.draw.lines(
            surface, color, False, [(cx - 7, cy), (cx - 2, cy + 6), (cx + 8, cy - 7)], 3
        )
    elif current.warning:
        pygame.draw.polygon(surface, color, [(cx, cy - 9), (cx + 10, cy + 8), (cx - 10, cy + 8)], 2)
        pygame.draw.line(surface, color, (cx, cy - 3), (cx, cy + 2), 2)
    else:
        pygame.draw.circle(surface, color, (cx, cy), 6, 2)
    surface.blit(text, (pill.x + 12 + icon, pill.centery - text.get_height() // 2))
    return pill


def idle_framing() -> Framing:
    """The framing to show when there is no camera picture."""
    return framing.Framing(framing.NO_HANDS)
