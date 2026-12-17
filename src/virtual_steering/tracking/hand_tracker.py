"""Hand detection with MediaPipe's HandLandmarker."""

from __future__ import annotations

from typing import cast

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from virtual_steering.datatypes import Color, Frame, Hands, Landmarks
from virtual_steering.tracking.model import ensure_model

# MediaPipe resizes its input to a small square anyway, so a frame this wide is all it needs.
INFERENCE_WIDTH = 640

# Pairs of landmark indices that form the hand skeleton (for drawing).
HAND_CONNECTIONS = [
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
]


class HandTracker:
    """MediaPipe's hand landmarker, set up for two hands in live video."""

    def __init__(self, max_hands: int = 2) -> None:
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model())),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_ts = -1

    def detect(self, frame_bgr: Frame, timestamp_ms: float) -> Hands:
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

    def close(self) -> None:
        """Release the model."""
        self._landmarker.close()


def shrink(frame: Frame, width: int = INFERENCE_WIDTH) -> Frame:
    """The frame scaled down to `width` pixels wide (unchanged if it is already that small)."""
    h, w = frame.shape[:2]
    if w <= width:
        return frame
    return cast(
        Frame,
        cv2.resize(frame, (width, max(1, round(h * width / w))), interpolation=cv2.INTER_AREA),
    )


def assign_sides(hands: list[Landmarks]) -> Hands:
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


def draw_hands(frame: Frame, hands: Hands, color: Color = (0, 255, 0)) -> Frame:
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
