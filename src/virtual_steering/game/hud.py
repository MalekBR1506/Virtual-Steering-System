"""In-game HUD: stats, controls help, steering bar, steering wheel, gesture and speed."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from virtual_steering.game import physics, theme
from virtual_steering.game import settings as s
from virtual_steering.steering.throttle import is_braking
from virtual_steering.steering.wheel import wheel_geometry

if TYPE_CHECKING:
    from virtual_steering.game.game import Game
    from virtual_steering.game.theme import Fonts

BAR_TOP = s.PLAY_HEIGHT
WHEEL_CENTER = (s.WIDTH // 2, BAR_TOP + s.HUD_HEIGHT // 2)
WHEEL_RADIUS = 46
MAX_WHEEL_ANGLE = 120

GESTURE_COLORS = {
    "DRIVE": theme.GOOD,
    "BRAKE": theme.BAD,
    "HOLD": theme.WARN,
    "NO HANDS": theme.TEXT_DIM,
    "KEYS": theme.INFO,
}

HELP_WEBCAM = ["Fists up: faster", "Fists down: slower", "Open a hand: brake", "Tilt hands: steer"]
HELP_KEYBOARD = ["Up / Down: faster / slower", "Space: brake", "Left / Right: steer"]


THROTTLE_BAR = pygame.Rect(548, BAR_TOP + 16, 14, s.HUD_HEIGHT - 32)


def throttle_levels(game: Game) -> tuple[float, float, bool]:
    """What the throttle bar shows: (pedal 0..1, where the pedal holds speed 0..1, braking)."""
    braking = is_braking(game.throttle)
    return game.pedal, physics.hold_pedal(game.speed_ratio), braking


_wheels: dict[tuple[float, int], pygame.Surface] = {}


def draw_wheel(
    surface: pygame.Surface, center: tuple[float, float], radius: float, angle_deg: float
) -> None:
    """Draw an anti-aliased steering wheel turned angle_deg degrees clockwise.

    The picture is made once per whole degree and reused.
    """
    key = (radius, round(angle_deg))
    small = _wheels.get(key)
    if small is None:
        if len(_wheels) > 600:
            _wheels.clear()
        small = _wheels[key] = _render_wheel(radius, key[1])
    surface.blit(small, small.get_rect(center=center))


def _render_wheel(radius: float, angle_deg: float) -> pygame.Surface:
    scale = 3  # draw large, then shrink for smooth edges
    size = int(radius * 2 * scale + 12 * scale)
    layer = pygame.Surface((size, size), pygame.SRCALPHA)
    mid = (size / 2, size / 2)
    wheel = wheel_geometry(mid, radius * scale, angle_deg)
    rim = int(wheel.rim_width)
    pygame.draw.circle(layer, (0, 0, 0, 90), (mid[0] + 3 * scale, mid[1] + 4 * scale), wheel.radius)
    for inner, outer in wheel.spokes:
        pygame.draw.line(layer, (96, 98, 110), inner, outer, int(rim * 0.9))
    pygame.draw.circle(layer, (34, 35, 42), mid, wheel.radius)
    pygame.draw.circle(layer, (0, 0, 0, 0), mid, wheel.radius - rim)
    # the inner circle must not erase the spokes: draw them again over the hole
    for inner, outer in wheel.spokes:
        pygame.draw.line(layer, (96, 98, 110), inner, outer, int(rim * 0.9))
    pygame.draw.circle(layer, (170, 172, 184), mid, wheel.radius, max(2, scale))
    pygame.draw.circle(layer, (120, 122, 134), mid, wheel.radius - rim, max(2, scale))
    pygame.draw.circle(layer, (58, 60, 70), mid, wheel.hub_radius)
    pygame.draw.circle(layer, theme.ACCENT, mid, wheel.hub_radius, max(2, scale))
    pygame.draw.circle(layer, (200, 202, 212), mid, wheel.hub_radius * 0.3)
    pygame.draw.line(layer, (235, 60, 60), wheel.marker[0], wheel.marker[1], int(rim * 0.8))
    return pygame.transform.smoothscale(layer, (size // scale, size // scale))


class Hud:
    """Draws the HUD. Keeps a smoothed wheel angle so the wheel turns fluidly."""

    def __init__(self, fonts: Fonts) -> None:
        self.fonts = fonts
        self.wheel_angle = 0.0

    def draw(
        self, surface: pygame.Surface, game: Game, angle: float, gesture: str, webcam_mode: bool
    ) -> None:
        """Draw the score, speed, steering wheel and throttle bar."""
        target = max(-MAX_WHEEL_ANGLE, min(MAX_WHEEL_ANGLE, angle))
        self.wheel_angle += (target - self.wheel_angle) * 0.35

        self._draw_stats(surface, game)
        self._draw_help(surface, HELP_WEBCAM if webcam_mode else HELP_KEYBOARD)
        pygame.draw.rect(surface, (14, 16, 24), (0, BAR_TOP, s.WIDTH, s.HUD_HEIGHT))
        pygame.draw.line(surface, (70, 76, 96), (0, BAR_TOP), (s.WIDTH, BAR_TOP), 2)
        self._draw_steering(surface, game.steer, angle)
        draw_wheel(surface, WHEEL_CENTER, WHEEL_RADIUS, self.wheel_angle)
        self._draw_throttle(surface, game)
        self._draw_gesture_and_speed(surface, game, gesture)

    def _draw_stats(self, surface: pygame.Surface, game: Game) -> None:
        f = self.fonts
        theme.draw_panel(surface, (16, 16, 230, 150))
        rows = [
            ("SCORE", f"{int(game.score)}"),
            ("DISTANCE", f"{int(game.distance_m)} m"),
            ("BEST", f"{max(game.best, int(game.score))}"),
        ]
        for i, (label, value) in enumerate(rows):
            y = 28 + i * 38
            theme.draw_text(surface, f.small, label, theme.TEXT_DIM, (34, y + 6))
            theme.draw_text(surface, f.medium, value, theme.TEXT, (214, y), "topright")
        theme.draw_text(
            surface,
            f.small,
            f"{game.difficulty.name}  -  level {game.level}",
            theme.TEXT_DIM,
            (34, 144),
        )

    def _draw_help(self, surface: pygame.Surface, lines: list[str]) -> None:
        f = self.fonts
        height = 40 + len(lines) * 24
        theme.draw_panel(surface, (16, 180, 230, height))
        theme.draw_text(surface, f.small, "CONTROLS", theme.TEXT_DIM, (34, 192))
        for i, line in enumerate(lines):
            theme.draw_text(surface, f.small, line, theme.TEXT, (34, 218 + i * 24))

    def _draw_steering(self, surface: pygame.Surface, steer: float, angle: float) -> None:
        f = self.fonts
        theme.draw_text(surface, f.small, "STEERING", theme.TEXT_DIM, (40, BAR_TOP + 24))
        theme.draw_text(
            surface,
            f.medium,
            f"{angle:+.0f}\N{DEGREE SIGN}",
            theme.TEXT,
            (330, BAR_TOP + 16),
            "topright",
        )
        bar = pygame.Rect(40, BAR_TOP + 62, 290, 14)
        pygame.draw.rect(surface, (60, 63, 76), bar, border_radius=7)
        half = bar.width // 2
        fill = int(abs(steer) * half)
        left = bar.centerx if steer >= 0 else bar.centerx - fill
        if fill:
            pygame.draw.rect(
                surface, theme.ACCENT, (left, bar.y, fill, bar.height), border_radius=7
            )
        pygame.draw.line(
            surface, theme.TEXT, (bar.centerx, bar.y - 4), (bar.centerx, bar.bottom + 4), 2
        )

    def _draw_throttle(self, surface: pygame.Surface, game: Game) -> None:
        pedal, hold, braking = throttle_levels(game)
        bar = THROTTLE_BAR
        pygame.draw.rect(surface, (60, 63, 76), bar, border_radius=7)
        fill = int(pedal * bar.height)
        if fill:
            pygame.draw.rect(
                surface, theme.ACCENT, (bar.x, bar.bottom - fill, bar.width, fill), border_radius=7
            )
        if braking:
            pygame.draw.rect(surface, theme.BAD, bar, 2, border_radius=7)
        y = bar.bottom - int(hold * bar.height)
        pygame.draw.line(surface, theme.TEXT, (bar.x - 5, y), (bar.right + 5, y), 2)
        theme.draw_text(surface, self.fonts.small, "HOLD", theme.TEXT_DIM, (bar.right + 9, y - 9))

    def _draw_gesture_and_speed(self, surface: pygame.Surface, game: Game, gesture: str) -> None:
        f = self.fonts
        color = GESTURE_COLORS.get(gesture, theme.TEXT)
        theme.draw_text(surface, f.small, "GESTURE", theme.TEXT_DIM, (630, BAR_TOP + 24))
        theme.draw_text(surface, f.large, gesture, color, (630, BAR_TOP + 44))
        theme.draw_text(
            surface, f.small, "SPEED", theme.TEXT_DIM, (s.WIDTH - 40, BAR_TOP + 24), "topright"
        )
        theme.draw_text(
            surface,
            f.large,
            f"{game.speed_kmh}",
            theme.TEXT,
            (s.WIDTH - 90, BAR_TOP + 44),
            "topright",
        )
        theme.draw_text(
            surface, f.small, "km/h", theme.TEXT_DIM, (s.WIDTH - 40, BAR_TOP + 70), "topright"
        )
