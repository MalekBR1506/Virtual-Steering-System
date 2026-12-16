"""Runs webcam capture and hand tracking in a background thread."""
import math
import threading
import time

import cv2

from steering.angle import palm_center
from steering.controls import ControlMapper, Controls
from tracking.hand_tracker import HandTracker, draw_hands
from tracking.overlay import draw_wheel
from tracking.webcam import Webcam

PREVIEW_SIZE = (240, 180)
LARGE_PREVIEW_SIZE = (400, 300)  # shown on the calibration screen


class HandController:
    """Keeps the latest Controls and an annotated preview frame up to date.

    Detection is slow compared to the game loop, so it runs in its own thread
    and the game just reads the latest result.
    """

    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.webcam = None
        self.tracker = None
        self.mapper = ControlMapper()
        self.error = None  # set if the camera could not be opened
        self._lock = threading.Lock()
        self._controls = Controls()
        self._preview = None  # RGB numpy array
        self._hands = None
        self.large_preview = False  # a bigger picture for the calibration screen
        self._running = False
        self._thread = None

    def start(self):
        """Start in the background; opening the camera happens in the thread."""
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        if self.tracker:
            self.tracker.close()
        if self.webcam:
            self.webcam.release()

    def get(self):
        """Return (controls, preview_rgb_or_None)."""
        with self._lock:
            return self._controls, self._preview

    def get_hands(self):
        """The Hands of the latest frame, or None before the first frame."""
        with self._lock:
            return self._hands

    def set_calibration(self, calibration):
        """Use a saved or fresh Calibration for steering."""
        self.mapper.steering.set_calibration(calibration)

    def _loop(self):
        try:
            self.webcam = Webcam(self.camera_index)
            self.tracker = HandTracker()
        except RuntimeError as error:
            self.error = str(error)
            return
        start = time.time()
        while self._running:
            frame = self.webcam.read()
            if frame is None:
                time.sleep(0.01)
                continue
            hands = self.tracker.detect(frame, (time.time() - start) * 1000)
            controls = self.mapper.update(hands)
            preview = self._make_preview(frame, hands, controls)
            with self._lock:
                self._controls = controls
                self._preview = preview
                self._hands = hands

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
