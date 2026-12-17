"""Steering angle from the line between two hands (pure logic, no webcam).

The camera image is mirrored before tracking (see tracking.webcam), so the hand
on the right of the image is the user's right hand. Turning an imaginary wheel
clockwise (right hand down, left hand up) gives a positive angle: steer right.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from virtual_steering.datatypes import Landmarks, Point
    from virtual_steering.steering.calibration import Calibration

# Landmarks around the palm: wrist and the base knuckle of each finger.
PALM_POINTS = (0, 5, 9, 13, 17)


def palm_center(hand: Landmarks) -> Point:
    """Average position of the palm landmarks of one hand."""
    xs = [hand[i][0] for i in PALM_POINTS]
    ys = [hand[i][1] for i in PALM_POINTS]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def steering_angle(left: Landmarks, right: Landmarks, aspect: float = 4 / 3) -> float:
    """Angle in degrees of the line from the left hand to the right hand.

    0 means level hands, positive means the right hand is lower (turn right),
    negative means the right hand is higher (turn left). `aspect` is
    width / height of the camera image, so normalized coordinates are
    converted to equal units before computing the angle.
    """
    lx, ly = palm_center(left)
    rx, ry = palm_center(right)
    dx = (rx - lx) * aspect
    dy = ry - ly
    return math.degrees(math.atan2(dy, dx))


def hand_distance(left: Landmarks, right: Landmarks, aspect: float = 4 / 3) -> float:
    """Distance between the two palm centers, in units of the image height."""
    lx, ly = palm_center(left)
    rx, ry = palm_center(right)
    return math.hypot((rx - lx) * aspect, ry - ly)


def wrap_angle(angle: float) -> float:
    """Wrap an angle in degrees into -180..180."""
    return (angle + 180.0) % 360.0 - 180.0


def apply_dead_zone(angle: float, dead_zone: float) -> float:
    """Zero out small angles; larger ones are shifted so output stays continuous."""
    if abs(angle) <= dead_zone:
        return 0.0
    return math.copysign(abs(angle) - dead_zone, angle)


def normalize(angle: float, dead_zone: float, max_angle: float, curve: float = 1.0) -> float:
    """Map an angle to a steering value in [-1, 1] using dead zone and max angle.

    curve > 1 makes small tilts give even smaller turns (finer control near
    the center) while the full tilt still gives full steering.
    """
    value = apply_dead_zone(angle, dead_zone) / (max_angle - dead_zone)
    value = max(-1.0, min(1.0, value))
    return math.copysign(abs(value) ** curve, value)


class Smoother:
    """Exponential moving average. Lower alpha means smoother but slower."""

    def __init__(self, alpha: float = 0.3) -> None:
        self.alpha = alpha
        self.value: float | None = None

    def update(self, x: float, alpha: float | None = None) -> float:
        """Move toward x. `alpha` overrides the default for this step."""
        if self.value is None:
            self.value = x
        else:
            self.value += (self.alpha if alpha is None else alpha) * (x - self.value)
        return self.value

    def reset(self) -> None:
        """Forget the previous value."""
        self.value = None


class SteeringController:
    """Turns hand positions into a smoothed steering value in [-1, 1]."""

    def __init__(
        self,
        dead_zone: float = 4.0,
        max_angle: float = 40.0,
        alpha: float = 0.3,
        aspect: float = 4 / 3,
        curve: float = 1.5,
        return_alpha: float = 0.6,
    ) -> None:
        self.dead_zone = dead_zone
        self.max_angle = max_angle
        self.aspect = aspect
        self.curve = curve
        self.return_alpha = return_alpha  # faster smoothing when hands are level
        self.smoother = Smoother(alpha)
        self.angle = 0.0  # last angle relative to the neutral pose, handy for display
        self.neutral = 0.0  # angle that counts as "straight" (from calibration)
        self.reference_distance = 0.0  # hand distance during calibration (0 = unknown)

    def set_calibration(self, calibration: Calibration) -> None:
        """Use the neutral angle and hand distance measured by the calibration screen."""
        self.neutral = calibration.neutral_angle
        self.reference_distance = calibration.hand_distance
        self.smoother.reset()

    def dead_zone_for(self, distance: float) -> float:
        """Hands that are closer together than at calibration are noisier: widen the dead zone."""
        if self.reference_distance <= 0 or distance <= 0:
            return self.dead_zone
        scale = max(0.75, min(1.5, self.reference_distance / distance))
        return self.dead_zone * scale

    def update(self, left: Landmarks, right: Landmarks) -> float:
        """Return the steering value for this frame."""
        self.angle = wrap_angle(steering_angle(left, right, self.aspect) - self.neutral)
        dead_zone = self.dead_zone_for(hand_distance(left, right, self.aspect))
        angle = max(-self.max_angle, min(self.max_angle, self.angle))
        # Straighten up quickly once the hands are level again.
        level = abs(angle) <= dead_zone
        smoothed = self.smoother.update(angle, self.return_alpha if level else None)
        return normalize(smoothed, dead_zone, self.max_angle, self.curve)

    def reset(self) -> None:
        """Call when the hands are lost so old angles don't leak in."""
        self.smoother.reset()
        self.angle = 0.0
