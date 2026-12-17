"""Framing guide: are both hands fully inside the camera picture, at a good distance?"""

from __future__ import annotations

from dataclasses import dataclass

from virtual_steering.datatypes import Hands

NO_HANDS, ONE_HAND, EDGE, CLOSE, GOOD = "no_hands", "one_hand", "edge", "close", "good"

EDGE_MARGIN = 0.02  # a landmark this close to the picture edge counts as touching it
MAX_HAND_SIZE = 0.5  # a hand taller than this fraction of the picture is too close

# Where each hand should be (left, top, right, bottom as fractions of the picture).
LEFT_ZONE = (0.05, 0.18, 0.46, 0.92)
RIGHT_ZONE = (0.54, 0.18, 0.95, 0.92)

MESSAGES = {
    NO_HANDS: "Show both hands",
    ONE_HAND: "Show both hands",
    EDGE: "Move back - a hand touches the edge",
    CLOSE: "Move back - hands are too close",
    GOOD: "Good position",
}


@dataclass
class Framing:
    """How well the hands sit in the picture."""

    status: str
    left_ok: bool = False  # the left hand is fully visible and not too close
    right_ok: bool = False

    @property
    def message(self) -> str:
        """A short hint for the player."""
        return MESSAGES[self.status]

    @property
    def good(self) -> bool:
        """True when the framing is fine."""
        return self.status == GOOD

    @property
    def warning(self) -> bool:
        """True when a hand is at the edge or too close."""
        return self.status in (EDGE, CLOSE)


def touches_edge(hand: list[tuple[float, float]], margin: float = EDGE_MARGIN) -> bool:
    """True when any landmark is within `margin` of the picture edge."""
    return any(x < margin or x > 1 - margin or y < margin or y > 1 - margin for x, y in hand)


def hand_size(hand: list[tuple[float, float]], aspect: float) -> float:
    """Height of the hand's bounding box as a fraction of the picture height."""
    xs = [p[0] for p in hand]
    ys = [p[1] for p in hand]
    return max(max(ys) - min(ys), (max(xs) - min(xs)) / aspect)


def hand_ok(hand: list[tuple[float, float]] | None, aspect: float) -> bool:
    """True when a hand is found, inside the picture and not too large."""
    return hand is not None and not touches_edge(hand) and hand_size(hand, aspect) <= MAX_HAND_SIZE


def assess(hands: Hands | None, aspect: float = 4 / 3) -> Framing:
    """Judge the framing of a Hands object. `aspect` is picture width / height."""
    if hands is None or not hands.any:
        return Framing(NO_HANDS)
    left_ok = hand_ok(hands.left, aspect)
    right_ok = hand_ok(hands.right, aspect)
    if not hands.both:
        return Framing(ONE_HAND, left_ok, right_ok)
    for hand in (hands.left, hands.right):
        if hand is not None and touches_edge(hand):
            return Framing(EDGE, left_ok, right_ok)
    if not (left_ok and right_ok):
        return Framing(CLOSE, left_ok, right_ok)
    return Framing(GOOD, True, True)
