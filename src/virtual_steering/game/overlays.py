"""Dialogs and messages drawn over the race: pause, game over and short notices."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from virtual_steering.game import settings as s
from virtual_steering.game import theme

if TYPE_CHECKING:
    from virtual_steering.datatypes import Color
    from virtual_steering.game.game import Game
    from virtual_steering.game.theme import Fonts
    from virtual_steering.game.ui import Menu

PANEL_W, PANEL_H = 420, 400
PANEL = pygame.Rect((s.WIDTH - PANEL_W) // 2, 90, PANEL_W, PANEL_H)
DIM_SHADE = (0, 0, 0, 140)
NOTICE_SHADE = (0, 0, 0, 160)


def draw_message(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    y: float,
    color: Color = (255, 255, 255),
) -> None:
    """A line of text on a dark rounded strip, centred at height y."""
    image = font.render(text, True, color)
    rect = image.get_rect(center=(s.WIDTH // 2, y))
    strip = pygame.Surface((rect.width + 32, rect.height + 14), pygame.SRCALPHA)
    pygame.draw.rect(strip, NOTICE_SHADE, strip.get_rect(), border_radius=10)
    surface.blit(strip, (rect.x - 16, rect.y - 7))
    surface.blit(image, rect)


def draw_dialog(surface: pygame.Surface, fonts: Fonts, title: str, menu: Menu) -> None:
    """Dim the screen and draw a panel with a title and a menu."""
    shade = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
    shade.fill(DIM_SHADE)
    surface.blit(shade, (0, 0))
    theme.draw_panel(surface, PANEL, radius=18)
    theme.draw_text(
        surface, fonts.large, title, theme.TEXT, (PANEL.centerx, PANEL.y + 60), "center"
    )
    menu.draw(surface, fonts.medium)


def draw_game_over(surface: pygame.Surface, fonts: Fonts, menu: Menu, game: Game) -> None:
    """The game over dialog with the score, best, distance and difficulty."""
    draw_dialog(surface, fonts, "GAME OVER", menu)
    c = PANEL.centerx
    theme.draw_text(
        surface, fonts.medium, f"Score  {int(game.score)}", theme.TEXT, (c, PANEL.y + 112), "center"
    )
    if game.new_best:
        theme.draw_text(
            surface, fonts.body, "NEW BEST!", theme.ACCENT, (c, PANEL.y + 150), "center"
        )
    else:
        theme.draw_text(
            surface, fonts.body, f"Best  {game.best}", theme.TEXT_DIM, (c, PANEL.y + 150), "center"
        )
    theme.draw_text(
        surface,
        fonts.small,
        f"Distance  {int(game.distance_m)} m",
        theme.TEXT_DIM,
        (c, PANEL.y + 184),
        "center",
    )
    theme.draw_text(
        surface,
        fonts.small,
        f"{game.difficulty.name}  -  level {game.level}",
        theme.TEXT_DIM,
        (c, PANEL.y + 208),
        "center",
    )
