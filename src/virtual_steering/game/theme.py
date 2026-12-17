"""Shared colors and fonts so every screen looks the same."""

from __future__ import annotations

import pygame
from pygame.font import Font
from pygame.rect import Rect
from pygame.surface import Surface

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

    def __init__(self) -> None:
        def make(size: int, bold: bool = True) -> Font:
            return pygame.font.SysFont(_FONT_NAMES, size, bold=bold)

        self.small = make(15)
        self.body = make(19)
        self.medium = make(26)
        self.large = make(40)
        self.title = make(68)


_panels: dict[tuple[tuple[int, int], int], Surface] = {}
_texts: dict[tuple[int, str, tuple[int, ...]], Surface] = {}
CACHE_LIMIT = 600  # surfaces kept per cache; the cache starts over when it is full


def draw_panel(surface: Surface, rect: Rect | tuple[int, int, int, int], radius: int = 12) -> None:
    """Translucent rounded panel (the picture is kept for the next frame)."""
    rect = pygame.Rect(rect)
    key = (rect.size, radius)
    layer = _panels.get(key)
    if layer is None:
        if len(_panels) >= CACHE_LIMIT:
            _panels.clear()
        layer = _panels[key] = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, PANEL, layer.get_rect(), border_radius=radius)
        pygame.draw.rect(layer, PANEL_BORDER, layer.get_rect(), 1, border_radius=radius)
    surface.blit(layer, rect.topleft)


def render_text(font: Font, text: str, color: tuple[int, int, int]) -> Surface:
    """The text as a surface. Rendering is slow and the HUD repeats the same words every frame."""
    key = (id(font), text, tuple(color))
    image = _texts.get(key)
    if image is None:
        if len(_texts) >= CACHE_LIMIT:
            _texts.clear()
        image = _texts[key] = font.render(text, True, color)
    return image


def draw_text(
    surface: Surface,
    font: Font,
    text: str,
    color: tuple[int, int, int],
    pos: tuple[float, float],
    anchor: str = "topleft",
) -> Rect:
    """Render text and place it by the given anchor (a pygame Rect attribute)."""
    image = render_text(font, text, color)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect
