"""Steering wheel geometry shared by the webcam overlay and the game HUD (pure logic)."""
import math
from dataclasses import dataclass

# Spoke directions at angle 0, in screen degrees (0 = right, 90 = down).
# Left, right and bottom: the classic T-shaped wheel.
SPOKE_ANGLES = (0, 90, 180)
MARKER_ANGLE = 270  # top of the wheel (12 o'clock mark)


@dataclass
class Wheel:
    center: tuple
    radius: float          # outer edge of the rim
    rim_width: float
    hub_radius: float
    spokes: list           # [(inner_point, outer_point), ...]
    marker: tuple          # (inner_point, outer_point) of the top mark


def point_on_circle(center, radius, angle_deg):
    """Point at `angle_deg` on a circle. Positive angles turn clockwise on screen."""
    a = math.radians(angle_deg)
    return center[0] + radius * math.cos(a), center[1] + radius * math.sin(a)


def wheel_geometry(center, radius, angle_deg):
    """Compute the wheel shapes for a wheel turned `angle_deg` degrees clockwise."""
    rim_width = max(3.0, radius * 0.16)
    hub_radius = radius * 0.24
    mid_rim = radius - rim_width / 2
    spokes = [
        (point_on_circle(center, hub_radius * 0.8, base + angle_deg),
         point_on_circle(center, mid_rim, base + angle_deg))
        for base in SPOKE_ANGLES
    ]
    marker_angle = MARKER_ANGLE + angle_deg
    marker = (point_on_circle(center, radius - rim_width, marker_angle),
              point_on_circle(center, radius, marker_angle))
    return Wheel(center, radius, rim_width, hub_radius, spokes, marker)
