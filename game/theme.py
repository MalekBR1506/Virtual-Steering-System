"""Shared colors and fonts so every screen looks the same."""
import pygame

PANEL = (14, 16, 24, 215)
PANEL_BORDER = (255, 255, 255, 40)
TEXT = (240, 242, 248)
TEXT_DIM = (160, 166, 180)
ACCENT = (255, 196, 0)
GOOD = (80, 220, 110)
BAD = (240, 90, 90)
WARN = (240, 200, 60)
INFO = (120, 180, 255)

_FONT_NAMES = "segoeui,arial,helvetica,dejavusans"


class Fonts:
    """Fonts used across the game. Create after pygame.init()."""

    def __init__(self):
        def make(size, bold=True):
            return pygame.font.SysFont(_FONT_NAMES, size, bold=bold)

        self.small = make(15)
        self.body = make(19)
        self.medium = make(26)
        self.large = make(40)
        self.title = make(68)


def draw_panel(surface, rect, radius=12):
    """Translucent rounded panel."""
    rect = pygame.Rect(rect)
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, PANEL, layer.get_rect(), border_radius=radius)
    pygame.draw.rect(layer, PANEL_BORDER, layer.get_rect(), 1, border_radius=radius)
    surface.blit(layer, rect.topleft)


def draw_text(surface, font, text, color, pos, anchor="topleft"):
    """Render text and place it by the given anchor (a pygame Rect attribute)."""
    image = font.render(text, True, color)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect
