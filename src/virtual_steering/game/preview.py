"""Webcam preview drawn in a corner of the game window, with the framing guide."""
import pygame

from virtual_steering.game import settings as s
from virtual_steering.game import theme
from virtual_steering.tracking import framing

# Preview widths, switched with the C key: a third of the window, then half, then small.
PREVIEW_WIDTHS = [320, 480, 240]


def draw_preview(surface, rgb_frame, margin=10):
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


def status_color(current):
    if current.good:
        return theme.GOOD
    return theme.BAD if current.warning else theme.WARN


def draw_status(surface, font, current, anchor, align="topright"):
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
        pygame.draw.lines(surface, color, False,
                          [(cx - 7, cy), (cx - 2, cy + 6), (cx + 8, cy - 7)], 3)
    elif current.warning:
        pygame.draw.polygon(surface, color, [(cx, cy - 9), (cx + 10, cy + 8), (cx - 10, cy + 8)], 2)
        pygame.draw.line(surface, color, (cx, cy - 3), (cx, cy + 2), 2)
    else:
        pygame.draw.circle(surface, color, (cx, cy), 6, 2)
    surface.blit(text, (pill.x + 12 + icon, pill.centery - text.get_height() // 2))
    return pill


def idle_framing():
    return framing.Framing(framing.NO_HANDS)
