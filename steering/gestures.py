"""Open hand / fist detection and the throttle decision (pure logic)."""
import math

OPEN = "open"
FIST = "fist"
UNKNOWN = "unknown"

ACCELERATE = "accelerate"
BRAKE = "brake"
NEUTRAL = "neutral"

WRIST = 0
# (tip, pip) landmark indices for index, middle, ring and pinky fingers.
FINGERS = ((8, 6), (12, 10), (16, 14), (20, 18))


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def extended_fingers(hand):
    """Count fingers whose tip is farther from the wrist than their middle joint.

    Comparing distances to the wrist works whatever the hand's rotation.
    """
    wrist = hand[WRIST]
    return sum(1 for tip, pip in FINGERS if _dist(hand[tip], wrist) > _dist(hand[pip], wrist))


def classify_hand(hand):
    """Return OPEN, FIST or UNKNOWN (in-between poses) for one hand."""
    count = extended_fingers(hand)
    if count >= 3:
        return OPEN
    if count <= 1:
        return FIST
    return UNKNOWN


def throttle_from_hands(left, right):
    """Both hands open -> ACCELERATE, both fists -> BRAKE, anything else NEUTRAL."""
    if left is None or right is None:
        return NEUTRAL
    a, b = classify_hand(left), classify_hand(right)
    if a == b == OPEN:
        return ACCELERATE
    if a == b == FIST:
        return BRAKE
    return NEUTRAL


class Debouncer:
    """Only switch to a new value after it has been seen `frames` times in a row.

    Stops a single misdetected frame from flipping between accelerate and brake.
    """

    def __init__(self, frames=3, initial=NEUTRAL):
        self.frames = frames
        self.value = initial
        self._candidate = initial
        self._count = 0

    def update(self, value):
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
