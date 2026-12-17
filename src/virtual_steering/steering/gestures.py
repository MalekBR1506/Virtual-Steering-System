"""Open hand / fist detection and the throttle decision (pure logic).

Controls work like gripping a real wheel: both hands closed drive the car,
opening a hand (one or both) brakes.
"""

from __future__ import annotations

import math

OPEN = "open"
FIST = "fist"
UNKNOWN = "unknown"

DRIVE = "drive"
BRAKE = "brake"
NEUTRAL = "neutral"

WRIST = 0
# (tip, pip) landmark indices for index, middle, ring and pinky fingers.
FINGERS = ((8, 6), (12, 10), (16, 14), (20, 18))


def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def extended_fingers(hand: list[tuple[float, float]]) -> int:
    """Count fingers whose tip is farther from the wrist than their middle joint.

    Comparing distances to the wrist works whatever the hand's rotation.
    """
    wrist = hand[WRIST]
    return sum(1 for tip, pip in FINGERS if _dist(hand[tip], wrist) > _dist(hand[pip], wrist))


def classify_hand(hand: list[tuple[float, float]]) -> str:
    """Return OPEN, FIST or UNKNOWN (in-between poses) for one hand."""
    count = extended_fingers(hand)
    if count >= 3:
        return OPEN
    if count <= 1:
        return FIST
    return UNKNOWN


def throttle_from_hands(
    left: list[tuple[float, float]] | None, right: list[tuple[float, float]] | None
) -> str:
    """Decide DRIVE, BRAKE or NEUTRAL from the two hands (either may be None).

    - any open hand -> BRAKE
    - both hands present and both fists -> DRIVE
    - anything else (a hand missing, an in-between pose) -> NEUTRAL
    """
    poses = [classify_hand(h) for h in (left, right) if h is not None]
    if OPEN in poses:
        return BRAKE
    if len(poses) == 2 and poses == [FIST, FIST]:
        return DRIVE
    return NEUTRAL


class Debouncer:
    """Only switch to a new value after it has been seen `frames` times in a row.

    Stops a single misdetected frame from flipping between accelerate and brake.
    """

    def __init__(self, frames: int = 3, initial: str = NEUTRAL) -> None:
        self.frames = frames
        self.value = initial
        self._candidate = initial
        self._count = 0

    def update(self, value: str) -> str:
        """Feed the newest value; returns the value once it has been stable for enough frames."""
        if value == self.value:
            self._candidate, self._count = value, 0
        elif value == self._candidate:
            self._count += 1
            if self._count >= self.frames:
                self.value, self._count = value, 0
        else:
            self._candidate, self._count = value, 1
            if self.frames <= 1:
                self.value, self._count = value, 0
        return self.value
