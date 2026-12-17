import pytest

from virtual_steering.game.game import Game
from virtual_steering.steering.calibration import Calibration, Calibrator
from virtual_steering.steering.controls import ControlMapper
from virtual_steering.steering.throttle import (
    BRAKE,
    COAST,
    DEAD_ZONE,
    FULL_DOWN,
    FULL_UP,
    LIFT_MAX,
    KeyboardThrottle,
    ThrottleController,
    hands_height,
    is_braking,
    throttle_from_offset,
)
from virtual_steering.tracking.hand_tracker import Hands

TIPS, PIPS = (8, 12, 16, 20), (6, 10, 14, 18)


def make_hand(cx, cy, extended=False):
    hand = [(cx, cy)] * 21
    for tip, pip in zip(TIPS, PIPS):
        hand[pip] = (cx, cy - 0.05)
        hand[tip] = (cx, cy - 0.15) if extended else (cx, cy - 0.01)
    return hand


def fists(height, extended=False):
    return Hands(left=make_hand(0.25, height, extended),
                 right=make_hand(0.75, height, extended))


# --- the height -> throttle mapping ----------------------------------------------------------

def test_neutral_height_holds_the_speed_inside_the_dead_zone():
    for offset in (0.0, DEAD_ZONE, -DEAD_ZONE, DEAD_ZONE / 2):
        assert throttle_from_offset(offset) == 0.0


def test_raising_the_hands_accelerates_in_proportion_up_to_full_throttle():
    values = [throttle_from_offset(o) for o in (0.04, 0.06, 0.08, 0.10, 0.12, FULL_UP, 0.3)]
    assert values == sorted(values)
    assert 0 < values[0] < values[-1] == 1.0
    mid = (DEAD_ZONE + FULL_UP) / 2
    assert throttle_from_offset(mid) == pytest.approx(0.5)             # proportional
    assert throttle_from_offset(FULL_UP) == pytest.approx(1.0)


def test_lowering_the_hands_slows_down_gently_never_as_hard_as_a_brake():
    values = [throttle_from_offset(-o) for o in (0.04, 0.08, 0.12, FULL_DOWN, 0.4)]
    assert values == sorted(values, reverse=True)
    assert values[-1] == pytest.approx(-LIFT_MAX)
    assert all(not is_braking(v) for v in values)
    assert -1 < -LIFT_MAX


def test_brake_value_is_minus_one_and_only_that_counts_as_braking():
    assert BRAKE == -1.0 and is_braking(-1.0) and is_braking(-1.5)
    assert not is_braking(-0.99) and not is_braking(0.0) and not is_braking(1.0)


# --- the controller: smoothing, calibration, distance -----------------------------------------

def hands_at(height):
    h = fists(height)
    return h.left, h.right


def test_height_is_the_average_of_both_hands():
    left, right = make_hand(0.2, 0.3), make_hand(0.8, 0.5)
    assert hands_height(left, right) == pytest.approx(0.4)


def test_controller_uses_the_calibrated_neutral_height():
    controller = ThrottleController()
    controller.set_calibration(Calibration(0, 0.5, neutral_height=0.62))
    for _ in range(30):
        assert controller.update(*hands_at(0.62)) == 0.0            # at neutral: hold
    for _ in range(30):
        up = controller.update(*hands_at(0.62 - 0.2))                # raised well above it
    assert up == pytest.approx(1.0, abs=0.01)
    for _ in range(30):
        down = controller.update(*hands_at(0.62 + 0.2))
    assert down == pytest.approx(-LIFT_MAX, abs=0.01)


def test_smoothing_stops_a_sudden_jump_but_settles():
    controller = ThrottleController()
    for _ in range(20):
        controller.update(*hands_at(0.5))
    first = controller.update(*hands_at(0.25))                       # hands jump up
    assert 0 < first < 1.0                                            # not instantly full
    for _ in range(30):
        last = controller.update(*hands_at(0.25))
    assert last == pytest.approx(1.0, abs=0.01)


def test_small_tremors_around_neutral_do_nothing():
    controller = ThrottleController()
    controller.set_calibration(Calibration(0, 0.5, 0.5))
    for i in range(60):
        jitter = 0.015 * (-1) ** i
        assert controller.update(*hands_at(0.5 + jitter)) == 0.0


def test_zones_widen_when_the_hands_are_nearer_than_at_calibration():
    controller = ThrottleController()
    assert controller.scale_for(0.5) == 1.0                           # no calibration yet
    controller.set_calibration(Calibration(0, 0.4, 0.5))
    assert controller.scale_for(0.4) == 1.0
    assert controller.scale_for(0.6) > 1.0 > controller.scale_for(0.3)
    assert 0.7 <= controller.scale_for(0.01) and controller.scale_for(9) <= 1.4


# --- the mapper: gestures decide, height sets the amount -------------------------------------

def mapper():
    m = ControlMapper(lost_after=3)
    m.set_calibration(Calibration(0, 0.5, neutral_height=0.5))
    return m


def settle(m, hands, n=40):
    for _ in range(n):
        c = m.update(hands)
    return c


def test_fists_raised_accelerate_lowered_slow_down_level_holds():
    assert settle(mapper(), fists(0.5)).throttle == 0.0
    assert settle(mapper(), fists(0.3)).throttle == pytest.approx(1.0, abs=0.02)
    low = settle(mapper(), fists(0.7)).throttle
    assert low == pytest.approx(-LIFT_MAX, abs=0.02) and not is_braking(low)


def test_an_open_hand_still_brakes_whatever_the_height():
    for height in (0.3, 0.5, 0.7):
        c = settle(mapper(), fists(height, extended=True))
        assert c.throttle == BRAKE and c.gesture == "BRAKE"


def test_from_brake_back_to_fists_starts_fresh_at_the_hands_height():
    m = mapper()
    settle(m, fists(0.3, extended=True))
    c = settle(m, fists(0.5), n=10)
    assert c.throttle == 0.0 and c.gesture == "DRIVE"


def test_hands_visible_but_not_gripping_coast_down():
    half = Hands(left=make_hand(0.25, 0.5), right=make_hand(0.75, 0.5))
    for hand in (half.left, half.right):          # two fingers out: an in-between pose
        hand[8], hand[12] = (hand[8][0], 0.2), (hand[12][0], 0.2)
        hand[6], hand[10] = (hand[6][0], 0.45), (hand[10][0], 0.45)
    c = settle(mapper(), half)
    assert c.gesture == "HOLD" and c.throttle == COAST


# --- calibration saves the neutral height -----------------------------------------------------

def level_hands(height, angle_offset=0.0):
    return Hands(left=make_hand(0.25, height), right=make_hand(0.75, height + angle_offset))


def test_calibration_measures_the_neutral_height():
    calibrator = Calibrator(hold=1.0)
    for _ in range(40):
        calibrator.update(level_hands(0.58), 1 / 20)
    assert calibrator.done and calibrator.result.neutral_height == pytest.approx(0.58, abs=0.01)


def test_moving_the_hands_up_or_down_restarts_the_calibration_timer():
    calibrator = Calibrator(hold=1.0)
    for _ in range(10):
        calibrator.update(level_hands(0.5), 1 / 20)
    calibrator.update(level_hands(0.7), 1 / 20)
    assert calibrator.elapsed == 0.0 and not calibrator.done


def test_neutral_height_is_saved_and_old_saves_without_it_are_ignored():
    saved = Calibration(2.0, 0.4, 0.55)
    assert Calibration.from_dict(saved.to_dict()) == saved
    assert Calibration.from_dict({"neutral_angle": 2.0, "hand_distance": 0.4}) is None
    assert Calibration.from_dict({"neutral_angle": 2.0, "hand_distance": 0.4,
                                  "neutral_height": 1.5}) is None


# --- keyboard: Up and Down work like raising and lowering the hands --------------------------

def test_keyboard_up_ramps_the_throttle_up_and_release_returns_to_hold():
    keys = KeyboardThrottle()
    values = [keys.update(1 / 60, True, False) for _ in range(60)]
    assert values == sorted(values) and values[0] < 0.1 and values[-1] == 1.0   # gradual
    back = [keys.update(1 / 60, False, False) for _ in range(60)]
    assert back == sorted(back, reverse=True) and back[-1] == 0.0


def test_keyboard_down_slows_down_gently_and_never_brakes():
    keys = KeyboardThrottle()
    values = [keys.update(1 / 60, False, True) for _ in range(120)]
    assert values[-1] == pytest.approx(-LIFT_MAX) and not any(is_braking(v) for v in values)


def test_keyboard_both_keys_cancel_and_reset_clears():
    keys = KeyboardThrottle()
    for _ in range(20):
        keys.update(1 / 60, True, False)
    value = keys.update(1 / 60, True, True)
    assert value < 1.0
    keys.reset()
    assert keys.update(1 / 60, False, False) == 0.0


# --- what the game does with it ---------------------------------------------------------------

def run_game(throttle, seconds=2.0, speed=400.0):
    game = Game()
    game.traffic.clear()
    game.speed = speed
    for _ in range(int(seconds * 60)):
        game.update(1 / 60, 0.0, throttle)
        game.traffic.clear()
    return game.speed


def test_hold_keeps_speed_raise_accelerates_lower_slows_gently_brake_is_hard():
    start = 400.0
    held = run_game(0.0)
    faster = run_game(1.0)
    half = run_game(0.5)
    slower = run_game(-LIFT_MAX)
    braked = run_game(BRAKE)
    assert held == pytest.approx(start)
    assert faster > half > held > slower > braked
    assert start - slower < start - braked                 # gentler than the brake
    assert start - slower < 0.5 * start                     # and gentle even over two seconds
