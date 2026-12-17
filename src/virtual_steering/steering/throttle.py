"""Analog throttle from hand height (pure logic, no webcam needed).

While both hands grip, how high they are held sets the throttle:

    hands at the calibrated neutral height  ->  0     hold the current speed
    hands raised                            ->  up to +1 (full throttle), in proportion
    hands lowered                           ->  down to -LIFT_MAX: slow down gently

A dead zone around the neutral height and smoothing keep small tremors from changing the
speed. Braking is separate (an open hand), see BRAKE.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from virtual_steering.datatypes import Landmarks
from virtual_steering.steering.angle import hand_distance, palm_center

if TYPE_CHECKING:
    from virtual_steering.steering.calibration import Calibration

BRAKE = -1.0  # the throttle value that means "brake" (open hand, or Space)
LIFT_MAX = 0.4  # lowest throttle when the hands are lowered: a gentle slow-down
COAST = -0.25  # throttle when the hands are visible but not gripping
DEFAULT_NEUTRAL = 0.5  # neutral height (0 = top of the picture, 1 = bottom) without calibration

DEAD_ZONE = 0.03  # height change (picture heights) around neutral that does nothing
FULL_UP = 0.14  # this far above neutral is full throttle
FULL_DOWN = 0.14  # this far below neutral is the gentlest slow-down limit
SMOOTHING = 0.35  # 0..1, higher follows the hands faster


def is_braking(throttle: float) -> bool:
    """True when the throttle is at the brake value."""
    return throttle <= BRAKE


def hands_height(left: Landmarks, right: Landmarks) -> float:
    """Average vertical position of the two palms (0 = top of the picture, 1 = bottom)."""
    return (palm_center(left)[1] + palm_center(right)[1]) / 2


def throttle_from_offset(
    offset: float,
    dead_zone: float = DEAD_ZONE,
    full_up: float = FULL_UP,
    full_down: float = FULL_DOWN,
    lift_max: float = LIFT_MAX,
) -> float:
    """Map how far the hands are above neutral (negative = below) to a throttle value."""
    if abs(offset) <= dead_zone:
        return 0.0
    if offset > 0:
        return min(1.0, (offset - dead_zone) / (full_up - dead_zone))
    return -lift_max * min(1.0, (-offset - dead_zone) / (full_down - dead_zone))


class ThrottleController:
    """Turns the hands' height into a smoothed throttle value."""

    def __init__(self, smoothing: float = SMOOTHING, aspect: float = 4 / 3) -> None:
        self.smoothing = smoothing
        self.aspect = aspect
        self.neutral = DEFAULT_NEUTRAL  # height that means "hold speed" (from calibration)
        self.reference_distance = 0.0  # hand distance during calibration (0 = unknown)
        self.offset = 0.0  # smoothed height above neutral, handy for display
        self._smoothed: float | None = None

    def set_calibration(self, calibration: Calibration) -> None:
        """Use the calibrated neutral height."""
        self.neutral = calibration.neutral_height
        self.reference_distance = calibration.hand_distance
        self.reset()

    def scale_for(self, distance: float) -> float:
        """Hands nearer the camera move more in the picture: widen the zones to match."""
        if self.reference_distance <= 0 or distance <= 0:
            return 1.0
        return max(0.7, min(1.4, distance / self.reference_distance))

    def update(self, left: Landmarks, right: Landmarks) -> float:
        """Return the throttle (-1..1) for the current hands."""
        raw = self.neutral - hands_height(left, right)  # above neutral is positive
        if self._smoothed is None:
            self._smoothed = raw
        else:
            self._smoothed += self.smoothing * (raw - self._smoothed)
        self.offset = self._smoothed
        scale = self.scale_for(hand_distance(left, right, self.aspect))
        return throttle_from_offset(
            self._smoothed, DEAD_ZONE * scale, FULL_UP * scale, FULL_DOWN * scale
        )

    def reset(self) -> None:
        """Forget the smoothed height."""
        self._smoothed = None
        self.offset = 0.0


class KeyboardThrottle:
    """Keyboard version of the hand height: Up raises it, Down lowers it, and it springs back
    to neutral (hold speed) when both are released. Returns the same throttle values."""

    RISE = 1.6  # virtual height units per second while a key is held
    RETURN = 2.5  # per second when released

    def __init__(self) -> None:
        self.height = 0.0  # -1 (lowest) .. 1 (highest)

    def update(self, dt: float, up: bool, down: bool) -> float:
        """Move the imagined hand height with Up and Down; return the throttle."""
        if up and not down:
            self.height = min(1.0, self.height + self.RISE * dt)
        elif down and not up:
            self.height = max(-1.0, self.height - self.RISE * dt)
        else:
            step = self.RETURN * dt
            self.height = (
                0.0
                if abs(self.height) <= step
                else self.height - step * (1 if self.height > 0 else -1)
            )
        if self.height > 0:
            return self.height
        return LIFT_MAX * self.height

    def reset(self) -> None:
        """Put the imagined hands back at neutral."""
        self.height = 0.0
