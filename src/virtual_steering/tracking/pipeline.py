"""Building blocks for the threaded camera pipeline: a latest-frame slot and meters."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from virtual_steering.datatypes import Frame


@dataclass
class Capture:
    """One camera picture with when it was taken."""

    image: Frame  # BGR numpy array
    captured_at: float  # time.perf_counter() when the camera delivered it
    seq: int


class LatestFrame:
    """A slot that holds only the newest frame.

    The capture thread keeps putting frames; the inference thread takes the
    newest one. If inference is slower than the camera, old frames are dropped
    instead of piling up, so the game always acts on a fresh picture.
    """

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._frame: Capture | None = None
        self._closed = False
        self.dropped = 0

    def put(self, frame: Capture) -> None:
        """Store a frame, replacing one nobody took."""
        with self._cond:
            if self._frame is not None:
                self.dropped += 1  # nobody took the previous frame in time
            self._frame = frame
            self._cond.notify()

    def get(self, timeout: float = 0.5) -> Capture | None:
        """Wait for a frame and take it. Returns None on timeout or when closed."""
        with self._cond:
            if self._frame is None and not self._closed:
                self._cond.wait(timeout)
            frame, self._frame = self._frame, None
            return frame

    def close(self) -> None:
        """Wake up any waiting reader and refuse more waiting."""
        with self._cond:
            self._closed = True
            self._cond.notify_all()


class RateMeter:
    """Events per second, smoothed. Reads 0 when nothing has happened for a while."""

    def __init__(self, smoothing: float = 0.2, stale_after: float = 1.0) -> None:
        self.smoothing = smoothing
        self.stale_after = stale_after
        self._last: float | None = None
        self._interval: float | None = None

    def tick(self, now: float | None = None) -> None:
        """Record that one frame happened."""
        now = time.perf_counter() if now is None else now
        if self._last is not None and now > self._last:
            gap = now - self._last
            if self._interval is None:
                self._interval = gap
            else:
                self._interval += self.smoothing * (gap - self._interval)
        self._last = now

    def rate(self, now: float | None = None) -> float:
        """Frames per second, or 0 when frames stopped coming."""
        now = time.perf_counter() if now is None else now
        if self._last is None or self._interval is None or now - self._last > self.stale_after:
            return 0.0
        return 1.0 / self._interval


class Average:
    """Exponential moving average of a measurement."""

    def __init__(self, smoothing: float = 0.15) -> None:
        self.smoothing = smoothing
        self.value: float | None = None

    def add(self, sample: float) -> float:
        """Add a sample and return the new smoothed value."""
        if self.value is None:
            self.value = sample
        else:
            self.value += self.smoothing * (sample - self.value)
        return self.value


@dataclass
class Stats:
    """What the debug overlay shows."""

    capture_fps: float = 0.0
    tracking_fps: float = 0.0
    latency_ms: float = 0.0  # camera frame -> picked up by the game
    inference_ms: float = 0.0  # time MediaPipe needs per frame
    confidence: float | None = None  # hand-tracking confidence 0..1, None without hands
    dropped: int = 0  # frames skipped because inference was busy
    camera_size: tuple[int, int] | None = None  # (width, height) the camera delivers
