"""Standalone webcam demo: python tools/camera_demo.py (press q to quit)."""

import time

import cv2

from virtual_steering.tracking.hand_tracker import HandTracker, draw_hands
from virtual_steering.tracking.webcam import Webcam


def main():
    tracker = HandTracker()
    start = time.time()
    with Webcam() as cam:
        while True:
            frame = cam.read()
            if frame is None:
                break
            hands = tracker.detect(frame, (time.time() - start) * 1000)
            draw_hands(frame, hands)
            cv2.imshow("Hand tracking", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    tracker.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
