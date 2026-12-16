"""Runs webcam capture and hand tracking in background threads.

Two threads work in a pipeline:

    capture thread  --(latest frame slot)-->  inference thread  -->  game reads results

The capture thread only reads the camera. The inference thread runs MediaPipe on
the newest frame; frames it has no time for are dropped, so the delay between
the camera and the car does not grow when tracking is slower than the camera.
"""
import math
import threading
import time

import cv2

from steering.angle import palm_center
from steering.controls import ControlMapper, Controls
from tracking.hand_tracker import HandTracker, draw_hands
from tracking.overlay import draw_wheel
from tracking.pipeline import Average, Frame, LatestFrame, RateMeter, Stats
from tracking.webcam import Webcam

PREVIEW_SIZE = (240, 180)
LARGE_PREVIEW_SIZE = (400, 300)  # shown on the calibration screen


def default_camera(index):
    return Webcam(index)


def default_tracker():
    return HandTracker()


class HandController:
    """Keeps the latest Controls and an annotated preview frame up to date."""

    def __init__(self, camera_index=0, camera_factory=default_camera,
                 tracker_factory=default_tracker):
        self.camera_index = camera_index
        self.camera_factory = camera_factory
        self.tracker_factory = tracker_factory
        self.mapper = ControlMapper()
        self.error = None  # set if the camera or the model could not be started
        self.large_preview = False  # a bigger picture for the calibration screen
        self.slot = LatestFrame()
        self._lock = threading.Lock()
        self._controls = Controls()
        self._preview = None  # RGB numpy array
        self._hands = None
        self._seq = 0              # results published so far
        self._read_seq = 0         # last result the game has picked up
        self._captured_at = None   # when the frame behind the latest result was captured
        self._confidence = None
        self._running = False
        self._threads = []
        self._capture_rate = RateMeter()
        self._tracking_rate = RateMeter()
        self._latency = Average()
        self._inference = Average()

    def start(self):
        """Start in the background; opening the camera and the model happens in the threads."""
        self._running = True
        self._threads = [
            threading.Thread(target=self._capture_loop, daemon=True, name="capture"),
            threading.Thread(target=self._inference_loop, daemon=True, name="inference"),
        ]
        for thread in self._threads:
            thread.start()

    def stop(self):
        self._running = False
        self.slot.close()
        for thread in self._threads:
            thread.join(timeout=5)

    def get(self):
        """Return (controls, preview_rgb_or_None)."""
        with self._lock:
            if self._seq != self._read_seq and self._captured_at is not None:
                self._read_seq = self._seq
                self._latency.add((time.perf_counter() - self._captured_at) * 1000)
            return self._controls, self._preview

    def get_hands(self):
        """The Hands of the latest frame, or None before the first frame."""
        with self._lock:
            return self._hands

    def set_calibration(self, calibration):
        """Use a saved or fresh Calibration for steering."""
        self.mapper.steering.set_calibration(calibration)

    def stats(self):
        with self._lock:
            return Stats(
                capture_fps=self._capture_rate.rate(),
                tracking_fps=self._tracking_rate.rate(),
                latency_ms=self._latency.value or 0.0,
                inference_ms=self._inference.value or 0.0,
                confidence=self._confidence,
                dropped=self.slot.dropped,
            )

    # --- threads -------------------------------------------------------------

    def _capture_loop(self):
        try:
            webcam = self.camera_factory(self.camera_index)
        except RuntimeError as error:
            self.error = str(error)
            self.slot.close()
            return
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
                self.slot.put(Frame(image, now, seq))
        finally:
            webcam.release()

    def _inference_loop(self):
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
                hands = tracker.detect(frame.image, (frame.captured_at - start) * 1000)
                controls = self.mapper.update(hands)
                preview = self._make_preview(frame.image, hands, controls)
                done = time.perf_counter()
                self._tracking_rate.tick(done)
                with self._lock:
                    self._inference.add((done - began) * 1000)
                    self._controls = controls
                    self._preview = preview
                    self._hands = hands
                    self._confidence = getattr(hands, "confidence", None)
                    self._captured_at = frame.captured_at
                    self._seq += 1
        finally:
            tracker.close()

    def _make_preview(self, frame, hands, controls):
        draw_hands(frame, hands)
        h, w = frame.shape[:2]
        if hands.both:
            a = palm_center(hands.left)
            b = palm_center(hands.right)
            pa, pb = (a[0] * w, a[1] * h), (b[0] * w, b[1] * h)
            center = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
            radius = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / 2
            draw_wheel(frame, center, radius, controls.angle)
        small = cv2.resize(frame, LARGE_PREVIEW_SIZE if self.large_preview else PREVIEW_SIZE)
        if controls.hands_lost:
            text, color = "Hands lost", (60, 60, 255)
        else:
            text, color = f"Angle {controls.angle:+.0f} deg", (0, 255, 0)
        cv2.putText(small, text, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(small, text, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        return cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
