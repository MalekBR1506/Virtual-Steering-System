"""Calibration: measure how the user holds their hands when they mean "straight".

The user holds both hands level for a couple of seconds. The average angle
between the hands becomes the neutral angle (so a camera that is slightly
tilted, or hands that are naturally a bit uneven, still steer straight) and the
distance between the hands is remembered to adapt the dead zone. The average height of the hands
becomes the neutral throttle height: held there, the car keeps its speed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from virtual_steering.steering.angle import hand_distance, steering_angle
from virtual_steering.steering.throttle import hands_height

if TYPE_CHECKING:
    from typing import Any

    from virtual_steering.datatypes import Hands

HOLD_SECONDS = 2.0
MAX_WANDER = 7.0  # degrees the angle may drift while holding still
MIN_DISTANCE = 0.18  # hands closer than this (image heights) are too close
MAX_NEUTRAL = 25.0  # a neutral angle further out than this is not "straight"
MAX_HEIGHT_WANDER = 0.06  # picture heights the hands may drift up or down while holding still

SHOW_HANDS = "Show both hands to the camera"
TOO_CLOSE = "Move your hands a bit further apart"
HOLD_STILL = "Hold still..."
STEADY = "Keep your hands level and steady"
DONE = "Done"


@dataclass
class Calibration:
    """The player's neutral pose: wheel angle, hand distance and hand height."""

    neutral_angle: float = 0.0  # degrees; subtracted from the measured angle
    hand_distance: float = 0.0  # image heights; 0 means unknown
    neutral_height: float = 0.5  # hand height (0 top .. 1 bottom) that holds the speed

    def to_dict(self) -> dict[str, float]:
        """The values as a dict, for saving."""
        return {
            "neutral_angle": self.neutral_angle,
            "hand_distance": self.hand_distance,
            "neutral_height": self.neutral_height,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Calibration | None:
        """Rebuild from saved data; returns None if it is missing or not sensible."""
        try:
            angle = float(data["neutral_angle"])
            distance = float(data["hand_distance"])
            height = float(data["neutral_height"])  # older saves lack it: calibrate again
        except (KeyError, TypeError, ValueError):
            return None
        if abs(angle) > MAX_NEUTRAL or not 0 < distance < 3 or not 0 < height < 1:
            return None
        return cls(angle, distance, height)


class Calibrator:
    """Collects samples while the hands are held steady and reports progress 0..1."""

    def __init__(self, hold: float = HOLD_SECONDS, aspect: float = 4 / 3) -> None:
        self.hold = hold
        self.aspect = aspect
        self.reset()

    def reset(self) -> None:
        """Start collecting again."""
        self.elapsed = 0.0
        self.angles: list[float] = []
        self.distances: list[float] = []
        self.heights: list[float] = []
        self.result: Calibration | None = None
        self.message = SHOW_HANDS

    @property
    def progress(self) -> float:
        """How far the calibration is, 0..1."""
        return 1.0 if self.result else min(1.0, self.elapsed / self.hold)

    @property
    def done(self) -> bool:
        """True once a calibration was computed."""
        return self.result is not None

    def update(self, hands: Hands | None, dt: float) -> float:
        """Feed the current hands; returns the progress. Call every frame."""
        if self.done:
            return 1.0
        if hands is None or hands.left is None or hands.right is None:
            self._restart(SHOW_HANDS)
            return 0.0
        angle = steering_angle(hands.left, hands.right, self.aspect)
        distance = hand_distance(hands.left, hands.right, self.aspect)
        height = hands_height(hands.left, hands.right)
        if distance < MIN_DISTANCE:
            self._restart(TOO_CLOSE)
            return 0.0
        if self.angles and abs(angle - self.angles[0]) > MAX_WANDER:
            self._restart(STEADY)  # the hands moved: start the timer again
            return 0.0
        if self.heights and abs(height - self.heights[0]) > MAX_HEIGHT_WANDER:
            self._restart(STEADY)
            return 0.0
        self.angles.append(angle)
        self.distances.append(distance)
        self.heights.append(height)
        self.elapsed += dt
        self.message = HOLD_STILL
        if self.elapsed >= self.hold:
            self.result = self._finish()
            self.message = DONE
        return self.progress

    def _restart(self, message: str) -> None:
        self.elapsed = 0.0
        self.angles = []
        self.distances = []
        self.heights = []
        self.message = message

    def _finish(self) -> Calibration:
        neutral = sum(self.angles) / len(self.angles)
        distance = sum(self.distances) / len(self.distances)
        neutral = max(-MAX_NEUTRAL, min(MAX_NEUTRAL, neutral))
        height = sum(self.heights) / len(self.heights)
        return Calibration(neutral, distance, height)
