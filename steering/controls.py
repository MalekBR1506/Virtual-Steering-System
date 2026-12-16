"""Turns detected hands into game controls (pure logic, no webcam needed)."""
from dataclasses import dataclass

from steering.angle import SteeringController, steering_angle
from steering.gestures import (
    ACCELERATE, BRAKE, FIST, NEUTRAL, OPEN, Debouncer, classify_hand, throttle_from_hands,
)

# Consecutive frames without both hands before they count as lost. This keeps
# a single missed detection from flashing "Hands lost".
LOST_AFTER_FRAMES = 8


@dataclass
class Controls:
    steer: float = 0.0      # -1 (left) .. 1 (right)
    throttle: float = 0.0   # -1 (brake) .. 1 (accelerate)
    hands_lost: bool = True
    angle: float = 0.0      # raw steering angle in degrees, for display
    gesture: str = "NONE"   # OPEN, FIST or NONE, for display


class ControlMapper:
    def __init__(self, steering=None, debouncer=None, lost_after=LOST_AFTER_FRAMES):
        self.steering = steering or SteeringController()
        self.debouncer = debouncer or Debouncer(frames=3)
        self.lost_after = lost_after
        self._missing = lost_after  # start in the "lost" state
        self._last = Controls()

    def update(self, hands):
        """Return Controls for this frame's Hands."""
        if not hands.both:
            self._missing += 1
            if self._missing >= self.lost_after:
                self.steering.reset()
                self.debouncer.update(NEUTRAL)
                self._last = Controls(hands_lost=True)
            return self._last

        self._missing = 0
        steer = self.steering.update(hands.left, hands.right)
        throttle = self.debouncer.update(throttle_from_hands(hands.left, hands.right))
        self._last = Controls(
            steer=steer,
            throttle={ACCELERATE: 1.0, BRAKE: -1.0}.get(throttle, 0.0),
            hands_lost=False,
            angle=steering_angle(hands.left, hands.right, self.steering.aspect),
            gesture=gesture_label(hands),
        )
        return self._last


def gesture_label(hands):
    """OPEN or FIST when both hands agree, otherwise NONE."""
    a, b = classify_hand(hands.left), classify_hand(hands.right)
    if a == b == OPEN:
        return "OPEN"
    if a == b == FIST:
        return "FIST"
    return "NONE"
