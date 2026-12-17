import pytest

from virtual_steering.game import physics
from virtual_steering.game import settings as s
from virtual_steering.game.difficulty import Difficulty
from virtual_steering.game.engine_model import IDLE_RPM, Drivetrain
from virtual_steering.game.game import Game
from virtual_steering.steering.throttle import BRAKE, LIFT_MAX


def simulate(throttle, seconds, start=0.0, dt=1 / 60):
    """Speed ratio after driving with a constant throttle command."""
    ratio = start
    for _ in range(int(seconds / dt)):
        pedal = physics.pedal_for(throttle, ratio)
        ratio = max(0.0, min(1.0, ratio + physics.acceleration(ratio, pedal) * dt))
    return ratio


def time_to(target, throttle=1.0, dt=1 / 60):
    ratio, t = 0.0, 0.0
    while ratio < target and t < 60:
        ratio += physics.acceleration(ratio, physics.pedal_for(throttle, ratio)) * dt
        t += dt
    return t


# --- the acceleration curve -------------------------------------------------------------------

def test_full_throttle_gets_to_top_speed_in_six_to_eight_seconds():
    assert 5.0 < time_to(0.95) < 7.0
    assert 6.0 < time_to(0.98) < 8.5
    assert simulate(1.0, 30) == pytest.approx(1.0, abs=0.001)       # and never beyond


def test_acceleration_is_strong_at_low_speed_and_fades_near_the_top():
    low = physics.acceleration(0.1, 1.0)
    mid = physics.acceleration(0.5, 1.0)
    high = physics.acceleration(0.9, 1.0)
    assert low > mid > high > 0
    assert low > 4 * high
    assert physics.acceleration(1.0, 1.0) == pytest.approx(0.0, abs=1e-9)
    assert physics.push(0.0) == s.ACCEL_RATE


def test_the_curve_is_smooth_with_no_steps():
    speeds = [i / 100 for i in range(100)]
    steps = [abs(physics.push(b) - physics.push(a)) for a, b in zip(speeds, speeds[1:])]
    assert max(steps) < 0.01


def test_half_throttle_is_slower_than_full_but_still_gets_going():
    assert physics.acceleration(0.3, 0.5) < physics.acceleration(0.3, 1.0)
    half = simulate(0.5, 10)
    assert 0.3 < half < simulate(1.0, 10)


# --- engine braking and holding ------------------------------------------------------------------

def test_coasting_slows_down_naturally_and_more_at_high_speed():
    assert physics.engine_braking(0.0) == 0.0
    drag = [physics.engine_braking(v) for v in (0.1, 0.5, 1.0)]
    assert 0 < drag[0] < drag[1] < drag[2]
    assert physics.acceleration(0.6, 0.0) == pytest.approx(-physics.engine_braking(0.6))
    assert simulate(-LIFT_MAX, 3, start=0.8) < 0.8
    assert simulate(-LIFT_MAX, 60, start=0.8) == pytest.approx(0.0, abs=0.001)  # rolls to a stop


def test_engine_braking_is_gentler_than_the_brake():
    assert physics.engine_braking(1.0) < s.BRAKE_DECEL / 3


def test_hold_throttle_keeps_any_speed_constant():
    for start in (0.1, 0.3, 0.5, 0.7, 0.9, 0.99):
        assert simulate(0.0, 5, start) == pytest.approx(start, abs=0.002)


def test_hold_pedal_rises_with_speed_like_a_real_car():
    pedals = [physics.hold_pedal(v / 10) for v in range(11)]
    assert pedals == sorted(pedals) and pedals[0] == 0 and pedals[-1] == pytest.approx(1.0)
    assert 0 < physics.hold_pedal(0.5) < 0.5


def test_pedal_follows_the_throttle_and_stays_in_range():
    for speed in (0.0, 0.2, 0.6, 1.0):
        hold = physics.hold_pedal(speed)
        assert physics.pedal_for(0.0, speed) == pytest.approx(hold)
        assert physics.pedal_for(1.0, speed) == pytest.approx(1.0)
        values = [physics.pedal_for(t / 10, speed) for t in range(-4, 11)]
        assert values == sorted(values)                       # lower hands, lower pedal
        assert all(0.0 <= v <= 1.0 for v in values)
        assert physics.pedal_for(-LIFT_MAX, speed) == pytest.approx(0.0, abs=1e-9)


# --- in the game ----------------------------------------------------------------------------

def run(throttle, seconds, speed=0.0, hands_lost=False):
    game = Game(difficulty=Difficulty("Flat", s.MAX_SPEED, 9, 1.0, 1.0))
    game.traffic.clear()
    game.speed = speed
    for _ in range(int(seconds * 60)):
        game.update(1 / 60, 0.0, throttle, hands_lost)
        game.traffic.clear()
    return game


def test_the_game_uses_the_curve_and_never_leaves_the_speed_range():
    game = run(1.0, 7.0)
    assert 0.93 * s.MAX_SPEED < game.speed <= s.MAX_SPEED
    assert 0 <= run(BRAKE, 10, speed=s.MAX_SPEED).speed
    assert run(1.0, 40).speed <= s.MAX_SPEED


def test_brake_beats_coasting_and_lost_hands_slow_the_car_too():
    start = 0.8 * s.MAX_SPEED
    braked = run(BRAKE, 1.0, start).speed
    coasted = run(-LIFT_MAX, 1.0, start).speed
    lost = run(1.0, 1.0, start, hands_lost=True).speed
    assert braked < lost < coasted < start


def test_the_game_reports_the_pedal_and_the_speed_ratio():
    game = run(1.0, 1.0)
    assert game.pedal == 1.0
    assert game.speed_ratio == pytest.approx(game.speed / s.MAX_SPEED)
    game = run(BRAKE, 0.1, speed=300)
    assert game.pedal == 0.0
    game = run(0.0, 0.5, speed=450)
    assert game.pedal == pytest.approx(physics.hold_pedal(0.5), abs=0.01)


# --- the engine sound follows the pedal, not only the speed -------------------------------

def settle(pedal, speed, seconds=2.0):
    car = Drivetrain()
    for _ in range(int(seconds * 60)):
        car.update(1 / 60, speed, pedal)
    return car


def test_more_pedal_means_higher_revs_and_more_power_at_the_same_speed():
    for speed in (0.0, 0.15, 0.5):
        closed, open_ = settle(0.0, speed), settle(1.0, speed)
        assert open_.rpm > closed.rpm
        assert open_.power > closed.power


def test_lifting_off_drops_the_revs_and_pressing_again_raises_them():
    car = settle(1.0, 0.1)
    full = car.rpm
    for _ in range(60):
        car.update(1 / 60, 0.1, 0.0)
    lifted = car.rpm
    assert lifted < full
    for _ in range(60):
        car.update(1 / 60, 0.1, 1.0)
    assert car.rpm > lifted
    assert settle(0.0, 0.0).rpm == pytest.approx(IDLE_RPM, abs=0.01)
