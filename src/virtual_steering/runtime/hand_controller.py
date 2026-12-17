"""Runs webcam capture and hand tracking in background threads.

Two threads work in a pipeline:

    capture thread  --(latest frame slot)-->  inference thread  -->  game reads results

The capture thread only reads the camera. The inference thread runs MediaPipe on
the newest frame; frames it has no time for are dropped, so the delay between
the camera and the car does not grow when tracking is slower than the camera.
"""

from __future__ import annotations

import math
import threading
import time
from typing import TYPE_CHECKING, cast

import cv2

from virtual_steering.runtime.overlay import draw_wheel
from virtual_steering.steering.angle import palm_center
from virtual_steering.steering.controls import ControlMapper, Controls
from virtual_steering.tracking import framing
from virtual_steering.tracking.hand_tracker import INFERENCE_WIDTH, HandTracker, draw_hands, shrink
from virtual_steering.tracking.pipeline import Average, Capture, LatestFrame, RateMeter, Stats
from virtual_steering.tracking.webcam import Webcam

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from virtual_steering.datatypes import Frame, Hands
    from virtual_steering.steering.calibration import Calibration
    from virtual_steering.tracking.framing import Framing

PREVIEW_WIDTH = 320  # a third of the window; the height follows the camera's aspect ratio
LARGE_PREVIEW_WIDTH = 400  # shown on the calibration screen


def default_camera(index: int, resolution: tuple[int, int] | None = None) -> Webcam:
    """Open a webcam (replaced in tests)."""
    return Webcam(index, resolution)


def default_tracker() -> HandTracker:
    """Create a hand tracker (replaced in tests)."""
    return HandTracker()


class HandController:
    """Keeps the latest Controls and an annotated preview frame up to date."""

    def __init__(
        self,
        camera_index: int = 0,
        resolution: tuple[int, int] | None | None = None,
        camera_factory: Callable[..., Any] = default_camera,
        tracker_factory: Callable[[], Any] = default_tracker,
    ) -> None:
        self.camera_index = camera_index
        self.resolution = resolution  # (width, height) or None for the widest mode
        self.camera_size: tuple[int, int] | None = (
            None  # what the camera really delivers, once it is open
        )
        self.preview_width = PREVIEW_WIDTH
        self.framing = framing.Framing(framing.NO_HANDS)
        self.camera_factory = camera_factory
        self.tracker_factory = tracker_factory
        self.mapper = ControlMapper()
        self.error: str | None = None  # set if the camera or the model could not be started
        self.large_preview = False  # a bigger picture for the calibration screen
        self.infer_width = INFERENCE_WIDTH  # width of the frame handed to MediaPipe
        self.tracking = True  # False: only show the picture, skip hand tracking
        self._opened = threading.Event()  # set once the camera has opened (or failed to)
        self.slot = LatestFrame()
        self._lock = threading.Lock()
        self._controls = Controls()
        self._preview: Frame | None = None  # RGB numpy array
        self._hands: Hands | None = None
        self._seq = 0  # results published so far
        self._read_seq = 0  # last result the game has picked up
        self._captured_at: float | None = None  # when the latest result's frame was captured
        self._confidence: float | None = None
        self._running = False
        self._threads: list[threading.Thread] = []
        self._capture_rate = RateMeter()
        self._tracking_rate = RateMeter()
        self._latency = Average()
        self._inference = Average()

    def start(self) -> None:
        """Start in the background; opening the camera and the model happens in the threads."""
        self._running = True
        self._threads = [
            threading.Thread(target=self._capture_loop, daemon=True, name="capture"),
            threading.Thread(target=self._inference_loop, daemon=True, name="inference"),
        ]
        for thread in self._threads:
            thread.start()

    def wait_opened(self, timeout: float = 5.0) -> bool:
        """Wait until the camera is open (or could not be), so nothing else probes it."""
        return self._opened.wait(timeout)

    def stop(self) -> None:
        """Stop the threads and release the camera."""
        self._running = False
        self.slot.close()
        for thread in self._threads:
            thread.join(timeout=5)

    def get(self) -> tuple[Controls, Frame | None]:
        """Return (controls, preview_rgb_or_None)."""
        with self._lock:
            if self._seq != self._read_seq and self._captured_at is not None:
                self._read_seq = self._seq
                self._latency.add((time.perf_counter() - self._captured_at) * 1000)
            return self._controls, self._preview

    def get_framing(self) -> Framing:
        """How well both hands are framed in the latest picture."""
        with self._lock:
            return self.framing

    def get_hands(self) -> Hands | None:
        """The Hands of the latest frame, or None before the first frame."""
        with self._lock:
            return self._hands

    def set_calibration(self, calibration: Calibration) -> None:
        """Use a saved or fresh Calibration for steering."""
        self.mapper.set_calibration(calibration)

    def stats(self) -> Stats:
        """Current frame rates and latency."""
        with self._lock:
            return Stats(
                capture_fps=self._capture_rate.rate(),
                tracking_fps=self._tracking_rate.rate(),
                latency_ms=self._latency.value or 0.0,
                inference_ms=self._inference.value or 0.0,
                confidence=self._confidence,
                dropped=self.slot.dropped,
                camera_size=self.camera_size,
            )

    def _capture_loop(self) -> None:
        try:
            webcam = self.camera_factory(self.camera_index, self.resolution)
        except RuntimeError as error:
            self.error = str(error)
            self.slot.close()
            self._opened.set()
            return
        self.camera_size = getattr(webcam, "size", None)
        self._opened.set()
        seq = 0
        try:
            while self._running:
                image = webcam.read()
                if image is None:
                    time.sleep(0.01)
                    continue
                now = time.perf_counter()
                seq += 1
                self._capture_rate.tick(now)
                self.slot.put(Capture(image, now, seq))
        finally:
            webcam.release()

    def _inference_loop(self) -> None:
        try:
            tracker = self.tracker_factory()
        except Exception as error:  # model download or MediaPipe setup failed
            self.error = f"Hand tracking could not start ({error})"
            return
        start = time.perf_counter()
        try:
            while self._running:
                frame = self.slot.get(timeout=0.1)
                if frame is None:
                    continue
                began = time.perf_counter()
                if not self.tracking:
                    self._publish_picture(frame, began)
                    continue
                hands = tracker.detect(
                    shrink(frame.image, self.infer_width), (frame.captured_at - start) * 1000
                )
                controls = self.mapper.update(hands)
                h, w = frame.image.shape[:2]
                current = framing.assess(hands, w / h)
                preview = self._make_preview(frame.image, hands, controls, current)
                done = time.perf_counter()
                self._tracking_rate.tick(done)
                with self._lock:
                    self._inference.add((done - began) * 1000)
                    self._controls = controls
                    self._preview = preview
                    self._hands = hands
                    self.framing = current
                    self._confidence = getattr(hands, "confidence", None)
                    self._captured_at = frame.captured_at
                    self._seq += 1
        finally:
            tracker.close()

    def _publish_picture(self, frame: Capture, began: float) -> None:
        """Keep the picture fresh while nothing needs hand tracking (menu, settings)."""
        preview = self._plain_preview(frame.image)
        done = time.perf_counter()
        self._tracking_rate.tick(done)
        with self._lock:
            self._preview = preview
            self._hands = None
            self._captured_at = frame.captured_at
            self._seq += 1

    def _plain_preview(self, frame: Frame) -> Frame:
        h, w = frame.shape[:2]
        width = LARGE_PREVIEW_WIDTH if self.large_preview else self.preview_width
        small = cast(
            "Frame",
            cv2.resize(frame, (width, max(1, round(width * h / w))), interpolation=cv2.INTER_AREA),
        )
        return cast("Frame", cv2.cvtColor(small, cv2.COLOR_BGR2RGB))

    def _make_preview(
        self, frame: Frame, hands: Hands, controls: Controls, current: Framing
    ) -> Frame:
        """The whole camera picture (never cropped), shrunk to the preview width."""
        h, w = frame.shape[:2]
        width = LARGE_PREVIEW_WIDTH if self.large_preview else self.preview_width
        small = cast(
            "Frame",
            cv2.resize(frame, (width, max(1, round(width * h / w))), interpolation=cv2.INTER_AREA),
        )
        sh, sw = small.shape[:2]
        draw_zones(small, current)
        draw_hands(small, hands)
        if hands.left is not None and hands.right is not None:
            a = palm_center(hands.left)
            b = palm_center(hands.right)
            pa, pb = (a[0] * sw, a[1] * sh), (b[0] * sw, b[1] * sh)
            center = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
            radius = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / 2
            draw_wheel(small, center, radius, controls.angle)
        if controls.hands_lost:
            text, color = "Hands lost", (60, 60, 255)
        else:
            text, color = f"Angle {controls.angle:+.0f} deg", (0, 255, 0)
        cv2.putText(small, text, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(small, text, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        return cast("Frame", cv2.cvtColor(small, cv2.COLOR_BGR2RGB))


def draw_zones(image: Frame, current: Framing) -> None:
    """Outline where each hand should be: green when that hand is well placed."""
    h, w = image.shape[:2]
    for zone, ok in ((framing.LEFT_ZONE, current.left_ok), (framing.RIGHT_ZONE, current.right_ok)):
        left, top, right, bottom = zone
        color = (80, 220, 90) if ok else (200, 200, 200)
        cv2.rectangle(
            image,
            (int(left * w), int(top * h)),
            (int(right * w), int(bottom * h)),
            color,
            1,
            cv2.LINE_AA,
        )
