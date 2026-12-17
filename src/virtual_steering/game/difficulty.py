"""Difficulty modes. A race starts gentler than the mode's full strength and builds up."""

from __future__ import annotations

from dataclasses import dataclass

from virtual_steering.game import settings as s


@dataclass(frozen=True)
class Difficulty:
    """One difficulty level: how fast, how busy, and how long the ramp-up lasts."""

    name: str
    max_speed: float  # top speed at full strength (pixels per second)
    traffic: int  # cars kept ahead of the player at full strength
    ramp_seconds: float  # race time until the mode reaches full strength
    start: float  # share of full strength at the start of a race


EASY = Difficulty("Easy", 700.0, 6, 120.0, 0.75)
NORMAL = Difficulty("Normal", s.MAX_SPEED, 9, 90.0, 0.7)
HARD = Difficulty("Hard", 1100.0, 12, 70.0, 0.75)
MODES = (EASY, NORMAL, HARD)
LEVELS = 5


def by_name(name: str | None) -> Difficulty:
    """The mode with this name (any capitalisation), or Normal if there is none."""
    return next((mode for mode in MODES if mode.name.lower() == str(name).lower()), NORMAL)


def next_mode(mode: Difficulty) -> Difficulty:
    """The difficulty after `mode`, wrapping around."""
    return MODES[(MODES.index(mode) + 1) % len(MODES)]


def progress(mode: Difficulty, elapsed: int | float) -> float:
    """How far into the ramp a race is, 0..1, easing in and out."""
    t = min(1.0, max(0.0, elapsed / mode.ramp_seconds))
    return t * t * (3 - 2 * t)


def strength(mode: Difficulty, elapsed: int | float) -> float:
    """Share of the mode's full strength after `elapsed` seconds of racing."""
    return mode.start + (1 - mode.start) * progress(mode, elapsed)


def level(mode: Difficulty, elapsed: int | float) -> int:
    """A whole number from 1 to LEVELS for the HUD."""
    return 1 + min(LEVELS - 1, int(progress(mode, elapsed) * LEVELS))
