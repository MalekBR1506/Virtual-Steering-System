import pytest

from virtual_steering.steering.wheel import point_on_circle, wheel_geometry


def approx(point, x, y):
    return point == (pytest.approx(x), pytest.approx(y))


def test_marker_is_at_the_top_when_straight():
    wheel = wheel_geometry((100, 100), 50, 0)
    assert approx(wheel.marker[1], 100, 50)


def test_right_spoke_points_right_when_straight():
    wheel = wheel_geometry((100, 100), 50, 0)
    assert any(outer[0] > 130 and abs(outer[1] - 100) < 1e-6 for _, outer in wheel.spokes)


def test_turning_right_moves_the_marker_to_the_right():
    # Clockwise on screen: the top mark swings toward the right side.
    wheel = wheel_geometry((100, 100), 50, 30)
    assert wheel.marker[1][0] > 100


def test_turning_left_moves_the_marker_to_the_left():
    wheel = wheel_geometry((100, 100), 50, -30)
    assert wheel.marker[1][0] < 100


def test_quarter_turn_puts_the_marker_on_the_right():
    wheel = wheel_geometry((100, 100), 50, 90)
    assert approx(wheel.marker[1], 150, 100)


def test_hands_line_follows_the_wheel_angle():
    # The line through the horizontal spoke matches the hand-to-hand angle, so a
    # wheel drawn between the hands lines up with them.
    wheel = wheel_geometry((100, 100), 50, 20)
    inner, outer = wheel.spokes[0]
    dx, dy = outer[0] - 100, outer[1] - 100
    import math

    assert math.degrees(math.atan2(dy, dx)) == pytest.approx(20)


def test_size_scales_with_radius():
    small = wheel_geometry((0, 0), 20, 0)
    large = wheel_geometry((0, 0), 80, 0)
    assert large.radius == 4 * small.radius
    assert large.hub_radius > small.hub_radius


def test_point_on_circle():
    assert approx(point_on_circle((0, 0), 10, 0), 10, 0)
    assert approx(point_on_circle((0, 0), 10, 90), 0, 10)
