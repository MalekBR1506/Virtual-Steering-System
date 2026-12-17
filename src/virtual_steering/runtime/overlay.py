"""Steering wheel drawn on top of the webcam image (OpenCV)."""

from __future__ import annotations

import cv2

from virtual_steering.datatypes import Frame, Point
from virtual_steering.steering.wheel import wheel_geometry

RIM = (40, 40, 46)
RIM_EDGE = (150, 150, 160)
SPOKE = (90, 90, 100)
MARKER = (40, 40, 255)  # BGR red


def _pt(p: tuple[float, float] | tuple[int, int]) -> tuple[int, int]:
    return int(round(p[0])), int(round(p[1]))


def draw_wheel(frame: Frame, center: Point, radius: float, angle_deg: float) -> Frame:
    """Draw a wheel at `center` (pixels), scaled to `radius`, turned by angle_deg."""
    wheel = wheel_geometry(center, radius, angle_deg)
    c = _pt(center)
    r = int(radius)
    rim = max(3, int(wheel.rim_width))
    aa = cv2.LINE_AA

    overlay = frame.copy()
    for inner, outer in wheel.spokes:
        cv2.line(overlay, _pt(inner), _pt(outer), SPOKE, max(3, rim), aa)
    cv2.circle(overlay, c, r - rim // 2, RIM, rim, aa)
    cv2.circle(overlay, c, int(wheel.hub_radius), (55, 55, 62), -1, aa)
    cv2.circle(overlay, c, int(wheel.hub_radius), RIM_EDGE, 2, aa)
    cv2.circle(overlay, c, max(2, int(wheel.hub_radius * 0.35)), RIM_EDGE, -1, aa)
    cv2.circle(overlay, c, r, RIM_EDGE, 2, aa)
    cv2.circle(overlay, c, r - rim, RIM_EDGE, 1, aa)
    cv2.line(overlay, _pt(wheel.marker[0]), _pt(wheel.marker[1]), MARKER, max(3, rim - 1), aa)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, dst=frame)
    return frame
