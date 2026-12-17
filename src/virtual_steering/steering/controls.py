"""Turns detected hands into game controls (pure logic, no webcam needed)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from virtual_steering.steering.angle import SteeringController
from virtual_steering.steering.gestures import BRAKE, DRIVE, NEUTRAL, Debouncer, throttle_from_hands
from virtual_steering.steering.throttle import BRAKE as BRAKE_THROTTLE
from virtual_steering.steering.throttle import COAST, ThrottleController

if TYPE_CHECKING:
    from typing import Any

    from virtual_steering.datatypes import Hands
    from virtual_steering.steering.calibration import Calibration

# Consecutive frames without a usable hand pose before the hands count as lost.
# This keeps a single missed detection from flashing "Hands lost".
LOST_AFTER_FRAMES = 8

# Labels shown in the HUD.
LABEL_DRIVE = "DRIVE"
LABEL_BRAKE = "BRAKE"
LABEL_HOLD = "HOLD"
LABEL_NO_HANDS = "NO HANDS"

LABELS = {DRIVE: LABEL_DRIVE, BRAKE: LABEL_BRAKE, NEUTRAL: LABEL_HOLD}


@dataclass
class Controls:
    """What the hands ask for this frame."""

    steer: float = 0.0  # -1 (left) .. 1 (right)
    # -1 brake, 0 hold the speed, 1 full throttle; between -1 and 0 the car slows down gently
    throttle: float = 0.0
    hands_lost: bool = True
    angle: float = 0.0  # raw steering angle in degrees, for display
    gesture: str = LABEL_NO_HANDS


class ControlMapper:
    """Turns hands into Controls: steering, throttle and the hands-lost flag."""

    def __init__(
        self,
        steering: Any | None = None,
        debouncer: Debouncer | None = None,
        lost_after: float = LOST_AFTER_FRAMES,
        throttle: ThrottleController | None = None,
    ) -> None:
        self.steering = steering or SteeringController()
        self.throttle = throttle or ThrottleController()
        self.debouncer = debouncer or Debouncer(frames=3)
        self.lost_after = lost_after
        self._missing = lost_after  # start in the "lost" state
        self._last = Controls()

    def set_calibration(self, calibration: Calibration) -> None:
        """Use the neutral angle, hand distance and neutral height from the calibration."""
        self.steering.set_calibration(calibration)
        self.throttle.set_calibration(calibration)

    def update(self, hands: Hands) -> Controls:
        """Return Controls for this frame's Hands."""
        decision = throttle_from_hands(hands.left, hands.right)
        # Steering needs both hands. A single open hand can still brake.
        usable = hands.both or (hands.any and decision == BRAKE)
        if not usable:
            return self._lost()

        self._missing = 0
        gesture = self.debouncer.update(decision)
        if gesture == BRAKE:
            throttle = BRAKE_THROTTLE
            self.throttle.reset()
        elif gesture == DRIVE and hands.left is not None and hands.right is not None:
            throttle = self.throttle.update(hands.left, hands.right)  # the hands' height
        else:
            throttle = COAST
            self.throttle.reset()
        if hands.left is not None and hands.right is not None:
            steer = self.steering.update(hands.left, hands.right)
            angle = self.steering.angle
        else:
            self.steering.reset()
            steer, angle = 0.0, 0.0
        self._last = Controls(
            steer=steer,
            throttle=throttle,
            hands_lost=False,
            angle=angle,
            gesture=LABELS[gesture],
        )
        return self._last

    def _lost(self) -> Controls:
        self._missing += 1
        if self._missing >= self.lost_after:
            self.steering.reset()
            self.throttle.reset()
            self.debouncer.update(NEUTRAL)
            self._last = Controls(hands_lost=True)
        return self._last
