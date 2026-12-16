"""Webcam capture with OpenCV."""
import sys

import cv2


class Webcam:
    """Thin wrapper around cv2.VideoCapture that returns mirrored frames."""

    def __init__(self, index=0, width=640, height=480):
        self.cap = _open(index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open webcam {index}")

    def read(self):
        """Return the next BGR frame (mirrored), or None if the read failed."""
        ok, frame = self.cap.read()
        if not ok:
            return None
        return cv2.flip(frame, 1)

    def release(self):
        self.cap.release()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()


def _open(index):
    """Open the camera. DirectShow starts much faster than the default on Windows."""
    if sys.platform.startswith("win"):
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
    return cv2.VideoCapture(index)
