import pytest

from virtual_steering.steering.angle import (
    Smoother,
    SteeringController,
    apply_dead_zone,
    normalize,
    palm_center,
    steering_angle,
)


def make_hand(cx, cy):
    """A synthetic hand with every landmark at one point."""
    return [(cx, cy)] * 21


def test_palm_center_is_average():
    hand = [(0.0, 0.0)] * 21
    hand[0] = (0.5, 0.5)
    hand[5] = (0.5, 0.5)
    hand[9] = (0.5, 0.5)
    hand[13] = (0.5, 0.5)
    hand[17] = (0.5, 0.5)
    assert palm_center(hand) == (0.5, 0.5)


def test_level_hands_give_zero():
    assert steering_angle(make_hand(0.2, 0.5), make_hand(0.8, 0.5)) == 0


def test_right_hand_lower_is_positive():
    assert steering_angle(make_hand(0.2, 0.4), make_hand(0.8, 0.6)) > 0


def test_right_hand_higher_is_negative():
    assert steering_angle(make_hand(0.2, 0.6), make_hand(0.8, 0.4)) < 0


def test_angle_is_45_when_equal_pixel_offsets():
    # With aspect 1 equal dx and dy is a 45 degree line.
    angle = steering_angle(make_hand(0.2, 0.2), make_hand(0.6, 0.6), aspect=1)
    assert angle == pytest.approx(45)


def test_dead_zone_swallows_small_angles():
    assert apply_dead_zone(3, 5) == 0
    assert apply_dead_zone(-5, 5) == 0


def test_dead_zone_is_continuous_outside():
    assert apply_dead_zone(15, 5) == 10
    assert apply_dead_zone(-15, 5) == -10


def test_normalize_is_clamped():
    assert normalize(100, 5, 45) == 1.0
    assert normalize(-100, 5, 45) == -1.0
    assert normalize(45, 5, 45) == 1.0
    assert normalize(25, 5, 45) == pytest.approx(0.5)


def test_smoother_first_value_passes_through():
    s = Smoother(0.5)
    assert s.update(10) == 10


def test_smoother_moves_toward_target():
    s = Smoother(0.5)
    s.update(0)
    assert s.update(10) == 5
    assert s.update(10) == 7.5


def test_smoother_reset():
    s = Smoother(0.5)
    s.update(10)
    s.reset()
    assert s.update(2) == 2


def test_controller_level_hands_steer_zero():
    c = SteeringController()
    assert c.update(make_hand(0.2, 0.5), make_hand(0.8, 0.5)) == 0


def test_controller_tilt_right_and_left():
    c = SteeringController(alpha=1.0)
    assert c.update(make_hand(0.3, 0.3), make_hand(0.7, 0.7)) > 0
    assert c.update(make_hand(0.3, 0.7), make_hand(0.7, 0.3)) < 0


def test_controller_ignores_jitter_inside_dead_zone():
    c = SteeringController(alpha=1.0, dead_zone=5)
    # about 2 degrees of tilt
    assert c.update(make_hand(0.2, 0.5), make_hand(0.8, 0.51)) == 0


def test_controller_reset_clears_state():
    c = SteeringController(alpha=0.1)
    c.update(make_hand(0.3, 0.3), make_hand(0.7, 0.7))
    c.reset()
    assert c.angle == 0.0
    assert c.update(make_hand(0.2, 0.5), make_hand(0.8, 0.5)) == 0


# --- Direction: what the user does, as seen on the mirrored image -------------


def user_hands(left_y, right_y):
    """Hands as the mirrored camera sees them: user's left hand on the left side."""
    return make_hand(0.25, left_y), make_hand(0.75, right_y)


def test_turning_wheel_clockwise_steers_right():
    # Right hand goes down, left hand goes up.
    left, right = user_hands(0.4, 0.6)
    assert SteeringController(alpha=1.0).update(left, right) > 0


def test_turning_wheel_counter_clockwise_steers_left():
    left, right = user_hands(0.6, 0.4)
    assert SteeringController(alpha=1.0).update(left, right) < 0


def test_level_hands_go_straight():
    left, right = user_hands(0.5, 0.5)
    assert SteeringController(alpha=1.0).update(left, right) == 0


def test_steering_is_proportional():
    small = SteeringController(alpha=1.0).update(*user_hands(0.47, 0.53))
    medium = SteeringController(alpha=1.0).update(*user_hands(0.43, 0.57))
    large = SteeringController(alpha=1.0).update(*user_hands(0.3, 0.7))
    assert 0 < small < medium < large <= 1.0


def test_small_tilt_gives_small_turn():
    # About 10 degrees of tilt must be well below full steering.
    assert SteeringController(alpha=1.0).update(*user_hands(0.4, 0.4 + 0.5 * 0.1763 * 0.75)) < 0.3


def test_car_straightens_when_hands_level_again():
    c = SteeringController()
    for _ in range(10):
        c.update(*user_hands(0.3, 0.7))
    assert c.update(*user_hands(0.5, 0.5)) > 0  # still easing back
    for _ in range(6):
        value = c.update(*user_hands(0.5, 0.5))
    assert value == 0


def test_curve_keeps_full_lock_at_max_tilt():
    assert normalize(45, 4, 40, curve=1.5) == 1.0
    assert normalize(-45, 4, 40, curve=1.5) == -1.0
    assert normalize(22, 4, 40, curve=1.5) < normalize(22, 4, 40, curve=1.0)
