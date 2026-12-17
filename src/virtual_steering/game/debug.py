"""Debug overlay (F3): frame rate, latency and hand-tracking confidence."""

from __future__ import annotations

import pygame
from pygame.surface import Surface

from virtual_steering.game import theme
from virtual_steering.game.theme import Fonts
from virtual_steering.tracking.pipeline import Stats

PANEL = pygame.Rect(262, 16, 200, 0)


def level_color(
    value: int | float, good: int | float, bad: int | float, higher_is_better: bool = True
) -> tuple[int, int, int]:
    """Green, yellow or red depending on where a value falls between two limits."""
    if not higher_is_better:
        value, good, bad = -value, -good, -bad
    if value >= good:
        return theme.GOOD
    if value >= bad:
        return theme.WARN
    return theme.BAD


def lines_for(fps: int | float, stats: Stats | None) -> list[tuple[str, str, tuple[int, int, int]]]:
    """The (label, text, color) rows of the overlay. `stats` is None without a camera."""
    rows = [("Game", f"{fps:.0f} fps", level_color(fps, 55, 30))]
    if stats is None:
        rows.append(("Camera", "keyboard mode", theme.TEXT_DIM))
        return rows
    if stats.camera_size:
        rows.append(("Picture", f"{stats.camera_size[0]}x{stats.camera_size[1]}", theme.TEXT_DIM))
    rows += [
        ("Camera", f"{stats.capture_fps:.0f} fps", level_color(stats.capture_fps, 25, 15)),
        ("Tracking", f"{stats.tracking_fps:.0f} fps", level_color(stats.tracking_fps, 25, 15)),
        (
            "Latency",
            f"{stats.latency_ms:.0f} ms",
            level_color(stats.latency_ms, 100, 200, higher_is_better=False),
        ),
        (
            "Inference",
            f"{stats.inference_ms:.0f} ms",
            level_color(stats.inference_ms, 30, 60, higher_is_better=False),
        ),
    ]
    if stats.confidence is None:
        rows.append(("Confidence", "no hands", theme.TEXT_DIM))
    else:
        rows.append(
            (
                "Confidence",
                f"{stats.confidence * 100:.0f}%",
                level_color(stats.confidence, 0.85, 0.6),
            )
        )
    rows.append(("Dropped", f"{stats.dropped} frames", theme.TEXT_DIM))
    return rows


class DebugOverlay:
    """Frame rate and camera timings, toggled with F3."""

    def __init__(self, fonts: Fonts) -> None:
        self.fonts = fonts
        self.visible = False

    def toggle(self) -> None:
        """Show or hide the overlay."""
        self.visible = not self.visible

    def draw(self, surface: Surface, fps: int | float, stats: Stats | None) -> None:
        """Draw the overlay if it is on."""
        if not self.visible:
            return
        rows = lines_for(fps, stats)
        row_h = 24
        rect = pygame.Rect(PANEL.x, PANEL.y, PANEL.width, 38 + row_h * len(rows))
        theme.draw_panel(surface, rect, radius=12)
        theme.draw_text(
            surface, self.fonts.small, "DEBUG  (F3)", theme.ACCENT, (rect.x + 14, rect.y + 10)
        )
        for i, (label, text, color) in enumerate(rows):
            y = rect.y + 36 + i * row_h
            theme.draw_text(surface, self.fonts.small, label, theme.TEXT_DIM, (rect.x + 14, y))
            theme.draw_text(
                surface, self.fonts.body, text, color, (rect.right - 14, y - 3), "topright"
            )
