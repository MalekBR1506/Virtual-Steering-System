"""Webcam capture with OpenCV.

The camera is opened at up to 1280x720 and the frames are never cropped, so MediaPipe sees the
whole sensor image. HD is plenty for hand tracking, and 1080p only costs frame rate and delay.
"""

from __future__ import annotations

import sys
from typing import Any, cast

import cv2

from virtual_steering.datatypes import Frame

# Modes tried, widest first, when the resolution is "auto".
AUTO_MODES: list[tuple[int, int]] = [(1280, 720), (640, 480)]
# What the settings screen offers: a label and the (width, height), None = auto.
RESOLUTIONS = [("Auto", None), ("1280x720", (1280, 720)), ("640x480", (640, 480))]
CAMERA_FPS = 30


def parse_resolution(text: str) -> tuple[int, int] | None:
    """'1280x720' -> (1280, 720); 'auto', None or anything unreadable -> None (auto)."""
    try:
        width, height = str(text).lower().split("x")
        size = (int(width), int(height))
    except ValueError:
        return None
    return size if size[0] > 0 and size[1] > 0 else None


def resolution_text(size: tuple[int, int] | None) -> str:
    """A resolution as text, e.g. "1280x720", or "auto"."""
    return "auto" if size is None else f"{size[0]}x{size[1]}"


class Webcam:
    """Thin wrapper around cv2.VideoCapture that returns mirrored, uncropped frames.

    `resolution` is a (width, height) to ask for, or None to pick the widest mode the
    camera really supports. `size` is what the camera actually delivers.
    """

    def __init__(
        self,
        index: int = 0,
        resolution: tuple[int, int] | None = None,
        capture: Any | None = None,
    ) -> None:
        self.cap = capture if capture is not None else _open(index)
        if not self.cap.isOpened():
            self.cap.release()
            raise RuntimeError(f"Could not open webcam {index}")
        self.size = self._negotiate(resolution)

    def _negotiate(self, resolution: tuple[int, int] | None) -> tuple[int, int]:
        """Ask for the wanted mode (or the widest one that works) and return the real size."""
        # Motion JPEG is what lets most webcams run HD modes at a full frame rate.
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # an old frame in the buffer is pure delay
        wanted = [resolution] if resolution else AUTO_MODES
        best = None
        for width, height in wanted:
            actual = self._set_mode(width, height)
            if actual[0] >= width * 0.98 and actual[1] >= height * 0.98:
                return actual
            if best is None or actual[0] * actual[1] > best[0] * best[1]:
                best = actual
        # Nothing matched exactly: keep the largest mode the camera gave us.
        if best is not None and self._current() != best:
            self._set_mode(*best)
        return self._current()

    def _set_mode(self, width: int, height: int) -> tuple[int, int]:
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        return self._current()

    def _current(self) -> tuple[int, int]:
        return (
            int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )

    def read(self) -> Frame | None:
        """Return the next BGR frame (mirrored), or None if the read failed."""
        ok, frame = self.cap.read()
        if not ok:
            return None
        return cast(Frame, cv2.flip(frame, 1))

    def release(self) -> None:
        """Release the camera."""
        self.cap.release()

    def __enter__(self) -> Webcam:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.release()


def _open(index: int) -> cv2.VideoCapture:
    """Open the camera. DirectShow starts much faster than the default on Windows."""
    if sys.platform.startswith("win"):
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
    return cv2.VideoCapture(index)
