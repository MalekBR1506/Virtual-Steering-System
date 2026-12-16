"""Calibration: measure how the user holds their hands when they mean "straight".

The user holds both hands level for a couple of seconds. The average angle
between the hands becomes the neutral angle (so a camera that is slightly
tilted, or hands that are naturally a bit uneven, still steer straight) and the
distance between the hands is remembered to adapt the dead zone.
"""
from dataclasses import dataclass

from steering.angle import hand_distance, steering_angle

HOLD_SECONDS = 2.0
MAX_WANDER = 7.0          # degrees the angle may drift while holding still
MIN_DISTANCE = 0.18       # hands closer than this (image heights) are too close
MAX_NEUTRAL = 25.0        # a neutral angle further out than this is not "straight"

SHOW_HANDS = "Show both hands to the camera"
TOO_CLOSE = "Move your hands a bit further apart"
HOLD_STILL = "Hold still..."
STEADY = "Keep your hands level and steady"
DONE = "Done"


@dataclass
class Calibration:
    neutral_angle: float = 0.0    # degrees; subtracted from the measured angle
    hand_distance: float = 0.0    # image heights; 0 means unknown

    def to_dict(self):
        return {"neutral_angle": self.neutral_angle, "hand_distance": self.hand_distance}

    @classmethod
    def from_dict(cls, data):
        """Rebuild from saved data; returns None if it is missing or not sensible."""
        try:
            angle = float(data["neutral_angle"])
            distance = float(data["hand_distance"])
        except (KeyError, TypeError, ValueError):
            return None
        if abs(angle) > MAX_NEUTRAL or not 0 < distance < 3:
            return None
        return cls(angle, distance)


class Calibrator:
    """Collects samples while the hands are held steady and reports progress 0..1."""

    def __init__(self, hold=HOLD_SECONDS, aspect=4 / 3):
        self.hold = hold
        self.aspect = aspect
        self.reset()

    def reset(self):
        self.elapsed = 0.0
        self.angles = []
        self.distances = []
        self.result = None
        self.message = SHOW_HANDS

    @property
    def progress(self):
        return 1.0 if self.result else min(1.0, self.elapsed / self.hold)

    @property
    def done(self):
        return self.result is not None

    def update(self, hands, dt):
        """Feed the current hands; returns the progress. Call every frame."""
        if self.done:
            return 1.0
        if hands is None or not hands.both:
            self._restart(SHOW_HANDS)
            return 0.0
        angle = steering_angle(hands.left, hands.right, self.aspect)
        distance = hand_distance(hands.left, hands.right, self.aspect)
        if distance < MIN_DISTANCE:
            self._restart(TOO_CLOSE)
            return 0.0
        if self.angles and abs(angle - self.angles[0]) > MAX_WANDER:
            self._restart(STEADY)   # the hands moved: start the timer again
            return 0.0
        self.angles.append(angle)
        self.distances.append(distance)
        self.elapsed += dt
        self.message = HOLD_STILL
        if self.elapsed >= self.hold:
            self.result = self._finish()
            self.message = DONE
        return self.progress

    def _restart(self, message):
        self.elapsed = 0.0
        self.angles = []
        self.distances = []
        self.message = message

    def _finish(self):
        neutral = sum(self.angles) / len(self.angles)
        distance = sum(self.distances) / len(self.distances)
        neutral = max(-MAX_NEUTRAL, min(MAX_NEUTRAL, neutral))
        return Calibration(neutral, distance)
