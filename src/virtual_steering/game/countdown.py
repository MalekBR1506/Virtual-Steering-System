"""3, 2, 1, GO! countdown timing and drawing."""

from __future__ import annotations

import pygame
from pygame.surface import Surface

from virtual_steering.game import settings as s
from virtual_steering.game import theme
from virtual_steering.game.theme import Fonts

STEPS = ("3", "2", "1", "GO!")
STEP_SECONDS = 0.9
GO_SECONDS = 0.7


class Countdown:
    """Pure timing logic plus a draw method. update() returns True when the step changes."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Start the countdown over."""
        self.index = 0
        self.t = 0.0
        self.finished = False
        self.just_started = True

    @property
    def label(self) -> str:
        """The text to show now (3, 2, 1 or GO)."""
        return STEPS[min(self.index, len(STEPS) - 1)]

    @property
    def is_go(self) -> bool:
        """True during the final GO step."""
        return self.index == len(STEPS) - 1

    @property
    def duration(self) -> float:
        """How long the current step lasts, in seconds."""
        return GO_SECONDS if self.is_go else STEP_SECONDS

    @property
    def progress(self) -> float:
        """0..1 through the current step."""
        return min(1.0, self.t / self.duration)

    def update(self, dt: float) -> str | None:
        """Advance. Returns the label of a step that has just begun, else None."""
        if self.finished:
            return None
        begun = None
        if self.just_started:
            self.just_started = False
            begun = self.label
        self.t += dt
        if self.t >= self.duration:
            self.t -= self.duration
            self.index += 1
            if self.index >= len(STEPS):
                self.index = len(STEPS) - 1
                self.finished = True
                return begun
            begun = self.label
        return begun

    def draw(self, surface: Surface, fonts: Fonts, hint: str = "") -> None:
        """Draw the current step and a hint below it."""
        if self.finished:
            return
        shade = pygame.Surface((s.WIDTH, s.PLAY_HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 90))
        surface.blit(shade, (0, 0))

        p = self.progress
        scale = 1.0 + 0.7 * (1 - _ease_out(min(1.0, p * 2.2)))  # pops in, settles
        alpha = 255 if p < 0.7 else int(255 * (1 - (p - 0.7) / 0.3))
        color = theme.GOOD if self.is_go else theme.ACCENT
        image = fonts.title.render(self.label, True, color)
        w, h = image.get_size()
        image = pygame.transform.smoothscale(image, (int(w * scale * 2.2), int(h * scale * 2.2)))
        image.set_alpha(max(0, alpha))
        surface.blit(image, image.get_rect(center=(s.WIDTH // 2, s.PLAY_HEIGHT // 2 - 30)))
        if hint:
            theme.draw_text(
                surface,
                fonts.medium,
                hint,
                theme.TEXT,
                (s.WIDTH // 2, s.PLAY_HEIGHT // 2 + 90),
                "center",
            )


def _ease_out(x: float) -> float:
    return 1 - (1 - x) ** 3
