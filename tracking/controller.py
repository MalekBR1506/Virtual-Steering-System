"""Runs webcam capture and hand tracking in a background thread."""
import threading
import time

import cv2

from steering.angle import palm_center
from steering.controls import ControlMapper, Controls
from tracking.hand_tracker import HandTracker, draw_hands
from tracking.webcam import Webcam

PREVIEW_SIZE = (240, 180)


class HandController:
    """Keeps the latest Controls and an annotated preview frame up to date.

    Detection is slow compared to the game loop, so it runs in its own thread
    and the game just reads the latest result.
    """

    def __init__(self, camera_index=0):
        self.webcam = Webcam(camera_index)  # raises RuntimeError if no camera
        self.tracker = HandTracker()
        self.mapper = ControlMapper()
        self._lock = threading.Lock()
        self._controls = Controls()
        self._preview = None  # RGB numpy array
        self._running = False
        self._thread = None

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        self.tracker.close()
        self.webcam.release()

    def get(self):
        """Return (controls, preview_rgb_or_None)."""
        with self._lock:
            return self._controls, self._preview

    def _loop(self):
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

    def _make_preview(self, frame, hands, controls):
        draw_hands(frame, hands)
        h, w = frame.shape[:2]
        if hands.both:
            a = palm_center(hands.left)
            b = palm_center(hands.right)
            cv2.line(frame, (int(a[0] * w), int(a[1] * h)),
                     (int(b[0] * w), int(b[1] * h)), (255, 200, 0), 4)
        text = "Hands lost" if controls.hands_lost else f"Angle {controls.angle:+.0f} deg"
        color = (0, 0, 255) if controls.hands_lost else (0, 255, 0)
        cv2.putText(frame, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)
        small = cv2.resize(frame, PREVIEW_SIZE)
        return cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
