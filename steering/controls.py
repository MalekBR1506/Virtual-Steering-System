"""Turns detected hands into game controls (pure logic, no webcam needed)."""
from dataclasses import dataclass

from steering.angle import SteeringController, steering_angle
from steering.gestures import BRAKE, DRIVE, NEUTRAL, Debouncer, throttle_from_hands

# Consecutive frames without a usable hand pose before the hands count as lost.
# This keeps a single missed detection from flashing "Hands lost".
LOST_AFTER_FRAMES = 8

# Labels shown in the HUD.
LABEL_DRIVE = "DRIVE"
LABEL_BRAKE = "BRAKE"
LABEL_HOLD = "HOLD"
LABEL_NO_HANDS = "NO HANDS"

THROTTLE = {DRIVE: 1.0, BRAKE: -1.0, NEUTRAL: 0.0}
LABELS = {DRIVE: LABEL_DRIVE, BRAKE: LABEL_BRAKE, NEUTRAL: LABEL_HOLD}


@dataclass
class Controls:
    steer: float = 0.0      # -1 (left) .. 1 (right)
    throttle: float = 0.0   # -1 (brake) .. 1 (drive)
    hands_lost: bool = True
    angle: float = 0.0      # raw steering angle in degrees, for display
    gesture: str = LABEL_NO_HANDS


class ControlMapper:
    def __init__(self, steering=None, debouncer=None, lost_after=LOST_AFTER_FRAMES):
        self.steering = steering or SteeringController()
        self.debouncer = debouncer or Debouncer(frames=3)
        self.lost_after = lost_after
        self._missing = lost_after  # start in the "lost" state
        self._last = Controls()

    def update(self, hands):
        """Return Controls for this frame's Hands."""
        decision = throttle_from_hands(hands.left, hands.right)
        # Steering needs both hands. A single open hand can still brake.
        usable = hands.both or (hands.any and decision == BRAKE)
        if not usable:
            return self._lost()

        self._missing = 0
        throttle = self.debouncer.update(decision)
        if hands.both:
            steer = self.steering.update(hands.left, hands.right)
            angle = steering_angle(hands.left, hands.right, self.steering.aspect)
        else:
            self.steering.reset()
            steer, angle = 0.0, 0.0
        self._last = Controls(
            steer=steer,
            throttle=THROTTLE[throttle],
            hands_lost=False,
            angle=angle,
            gesture=LABELS[throttle],
        )
        return self._last

    def _lost(self):
        self._missing += 1
        if self._missing >= self.lost_after:
            self.steering.reset()
            self.debouncer.update(NEUTRAL)
            self._last = Controls(hands_lost=True)
        return self._last
