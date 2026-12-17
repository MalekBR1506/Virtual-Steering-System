"""Performance levels: how much work the camera pipeline and the road drawing do per frame."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Performance:
    """A performance level: camera size, tracking size and road detail."""

    name: str
    camera: tuple[int, int]  # camera resolution used when the setting is "Auto"
    infer_width: int  # width of the frame given to hand tracking
    road_segments: int  # how far ahead the road is drawn
    scenery: bool  # small roadside objects (bushes, rocks, signs)


HIGH = Performance("High", (1280, 720), 640, 110, True)
BALANCED = Performance("Balanced", (1280, 720), 480, 80, True)
LOW = Performance("Low", (640, 480), 320, 50, False)
LEVELS = (HIGH, BALANCED, LOW)


def by_name(name: str, default: None = None) -> Performance:
    """The level with this name (any capitalisation), or `default` (the PC's best) if unknown."""
    found = next((p for p in LEVELS if p.name.lower() == str(name).lower()), None)
    return found or default or recommended()


def recommended(cpu_count: int | None = None) -> Performance:
    """The level this PC should handle best, judged by its processor threads."""
    threads = cpu_count if cpu_count is not None else (os.cpu_count() or 4)
    if threads >= 8:
        return HIGH
    return BALANCED if threads >= 4 else LOW
