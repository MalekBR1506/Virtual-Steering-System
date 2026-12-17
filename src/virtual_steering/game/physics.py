"""Longitudinal car physics in speed ratios (0 = standing, 1 = top speed), per second.

The pedal sets how much of the engine's push is used. The push is strong at low speed and
fades towards the top speed, so the car pulls hard from a standstill and creeps up to the
end. Lifting off lets engine braking slow the car down on its own.
"""

from __future__ import annotations

from virtual_steering.game import settings as s


def engine_braking(speed: float) -> float:
    """Slow-down with the pedal released: a little rolling drag plus engine braking."""
    if speed <= 0:
        return 0.0
    return s.ENGINE_BRAKE * (s.ROLLING_DRAG + (1 - s.ROLLING_DRAG) * speed)


def push(speed: float) -> float:
    """Acceleration at full pedal, before drag."""
    return s.ACCEL_RATE * (1 - speed * speed)


def hold_pedal(speed: float) -> float:
    """The pedal position that keeps the speed constant (it rises with speed)."""
    drag = engine_braking(speed)
    return drag / (push(speed) + drag)


def pedal_for(throttle: int | float, speed: float) -> float:
    """Pedal position 0..1 for a throttle command from the hands or keys.

    0 holds the speed, 1 is full pedal, and negative values (above the brake) ease off
    towards a closed pedal so that engine braking slows the car down gently.
    """
    hold = hold_pedal(speed)
    if throttle >= 0:
        return hold + min(1.0, throttle) * (1 - hold)
    return max(0.0, hold * (1 + max(throttle, -s.LIFT_LIMIT) / s.LIFT_LIMIT))


def acceleration(speed: float, pedal: float) -> float:
    """Net acceleration (speed ratio per second) at a pedal position 0..1."""
    return pedal * push(speed) - (1 - pedal) * engine_braking(speed)
