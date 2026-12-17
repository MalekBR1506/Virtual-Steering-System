import numpy as np

from virtual_steering.tracking.overlay import draw_wheel


def blank():
    return np.zeros((480, 640, 3), dtype=np.uint8)


def test_wheel_draws_pixels_around_the_center():
    frame = blank()
    draw_wheel(frame, (320, 240), 100, 0)
    assert frame.any()
    assert frame[240, 320].any()      # hub
    assert frame[0:130].sum() == 0     # nothing far above the wheel


def test_wheel_rotates_with_the_angle():
    a, b = blank(), blank()
    draw_wheel(a, (320, 240), 100, 0)
    draw_wheel(b, (320, 240), 100, 40)
    assert not np.array_equal(a, b)


def test_wheel_scales_with_the_distance_between_hands():
    small, large = blank(), blank()
    draw_wheel(small, (320, 240), 40, 0)
    draw_wheel(large, (320, 240), 160, 0)
    assert np.count_nonzero(large) > np.count_nonzero(small)
