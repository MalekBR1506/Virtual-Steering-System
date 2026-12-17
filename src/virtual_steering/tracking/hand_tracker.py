"""Hand detection with MediaPipe's HandLandmarker."""
from dataclasses import dataclass, field

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from virtual_steering.tracking.model import ensure_model

# MediaPipe resizes its input to a small square anyway, so a frame this wide is all it needs.
INFERENCE_WIDTH = 640

# Pairs of landmark indices that form the hand skeleton (for drawing).
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


@dataclass
class Hands:
    """Detected hands as lists of 21 (x, y) points, normalized to 0..1.

    Hands are assigned by position on the mirrored image: `left` is the hand
    on the left side of the screen. Either may be None.
    """
    left: list = field(default=None)
    right: list = field(default=None)
    confidence: float = None   # mean detection confidence of the hands, 0..1

    @property
    def both(self):
        return self.left is not None and self.right is not None

    @property
    def any(self):
        return self.left is not None or self.right is not None


class HandTracker:
    def __init__(self, max_hands=2):
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model())),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_ts = -1

    def detect(self, frame_bgr, timestamp_ms):
        """Detect hands in a BGR frame (already shrunk, see `shrink`) and return a Hands object."""
        # Timestamps must strictly increase for VIDEO mode.
        timestamp_ms = max(int(timestamp_ms), self._last_ts + 1)
        self._last_ts = timestamp_ms
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, timestamp_ms)
        hands = [[(p.x, p.y) for p in lm] for lm in result.hand_landmarks]
        scores = [cats[0].score for cats in result.handedness if cats]
        found = assign_sides(hands)
        found.confidence = sum(scores) / len(scores) if scores else None
        return found

    def close(self):
        self._landmarker.close()


def shrink(frame, width=INFERENCE_WIDTH):
    """The frame scaled down to `width` pixels wide (unchanged if it is already that small)."""
    h, w = frame.shape[:2]
    if w <= width:
        return frame
    return cv2.resize(frame, (width, max(1, round(h * width / w))), interpolation=cv2.INTER_AREA)


def assign_sides(hands):
    """Turn a list of hands into a Hands object, ordered by wrist x position."""
    hands = sorted(hands, key=lambda h: h[0][0])
    if len(hands) >= 2:
        return Hands(left=hands[0], right=hands[-1])
    if len(hands) == 1:
        # A lone hand is assigned by which half of the image it is in.
        if hands[0][0][0] < 0.5:
            return Hands(left=hands[0])
        return Hands(right=hands[0])
    return Hands()


def draw_hands(frame, hands, color=(0, 255, 0)):
    """Draw landmarks and skeleton for every detected hand onto the frame."""
    h, w = frame.shape[:2]
    for hand in (hands.left, hands.right):
        if hand is None:
            continue
        pts = [(int(x * w), int(y * h)) for x, y in hand]
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], color, 2)
        for p in pts:
            cv2.circle(frame, p, 3, (0, 0, 255), -1)
    return frame
