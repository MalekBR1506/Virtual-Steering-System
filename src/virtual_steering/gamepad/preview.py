"""Small always-on-top window that shows what the gamepad mode is doing."""

from __future__ import annotations

import cv2
import numpy as np

from virtual_steering.datatypes import Frame

TITLE = "Virtual Steering - gamepad"
WIDTH, BAR_HEIGHT = 240, 84


def compose(
    preview_rgb: Frame | None,
    state: tuple[float, float, float],
    gesture: str,
) -> Frame:
    """Build the window picture: the camera preview above a few bars showing the output.

    `state` is (stick_x, left_trigger, right_trigger) as sent to the virtual controller.
    """
    stick, left, right = state
    if preview_rgb is None:
        top = np.zeros((180, WIDTH, 3), np.uint8)
        cv2.putText(
            top, "Starting camera...", (24, 96), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1
        )
    else:
        # keep the camera's proportions; 16:9 and 4:3 pictures both fit the same box
        h, w = preview_rgb.shape[:2]
        scale = min(WIDTH / w, 180 / h)
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        top = np.zeros((180, WIDTH, 3), np.uint8)
        picture = cv2.cvtColor(cv2.resize(preview_rgb, size), cv2.COLOR_RGB2BGR)
        y, x = (180 - size[1]) // 2, (WIDTH - size[0]) // 2
        top[y : y + size[1], x : x + size[0]] = picture
    bar = np.full((BAR_HEIGHT, WIDTH, 3), (30, 26, 22), np.uint8)
    # steering: left stick, centred bar
    cv2.putText(bar, "Stick", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)
    cv2.rectangle(bar, (60, 8), (232, 22), (70, 66, 60), -1)
    mid = 146
    cv2.rectangle(bar, (mid, 8), (int(mid + stick * 86), 22), (0, 200, 255), -1)
    cv2.line(bar, (mid, 6), (mid, 24), (255, 255, 255), 1)
    # triggers
    for row, (name, value, color) in enumerate(
        (("LT brake", left, (60, 60, 240)), ("RT drive", right, (90, 210, 90)))
    ):
        y = 32 + row * 20
        cv2.putText(bar, name, (8, y + 11), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1)
        cv2.rectangle(bar, (80, y), (232, y + 14), (70, 66, 60), -1)
        cv2.rectangle(bar, (80, y), (int(80 + value * 152), y + 14), color, -1)
    cv2.putText(
        bar,
        f"{gesture}   (Q: stop)",
        (8, BAR_HEIGHT - 6),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.42,
        (160, 160, 160),
        1,
    )
    return np.vstack([top, bar])


class PreviewWindow:
    """A small always-on-top window that shows the camera picture and what the gamepad sends."""

    def __init__(self) -> None:
        cv2.namedWindow(TITLE, cv2.WINDOW_AUTOSIZE)
        cv2.setWindowProperty(TITLE, cv2.WND_PROP_TOPMOST, 1)
        cv2.moveWindow(TITLE, 20, 20)
        self.closed = False

    def show(
        self, preview_rgb: Frame | None, state: tuple[float, float, float], gesture: str
    ) -> None:
        """Draw one picture. Sets `closed` when the user closes the window or presses Q / Esc."""
        cv2.imshow(TITLE, compose(preview_rgb, state, gesture))
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27) or cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1:
            self.closed = True

    def close(self) -> None:
        """Close the window."""
        cv2.destroyWindow(TITLE)
