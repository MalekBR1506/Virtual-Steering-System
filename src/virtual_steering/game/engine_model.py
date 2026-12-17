"""A tiny drivetrain: five gears, so the revs rise, drop a little at each shift and rise again.

Pure logic, no audio. `rpm` runs from 0 (nothing) to 1 (redline); IDLE_RPM is the idle.
"""

from __future__ import annotations

import math

IDLE_RPM = 0.12
GEAR_TOPS = (0.30, 0.48, 0.65, 0.82, 1.0)  # speed (fraction of top speed) at redline, per gear
UPSHIFT_AT = 0.90  # change up at this fraction of a gear's top speed
DOWNSHIFT_AT = 0.80  # change down below this fraction of the lower gear's
SHIFT_TIME = 0.28  # seconds the power is cut while changing gear
LOAD_REVS = 0.06  # extra revs at full pedal compared with a closed pedal
SHIFT_DIP = 0.05  # the revs sag a little extra while the clutch is out


def clamp(value: int | float, low: float = 0.0, high: float = 1.0) -> float:
    """Limit `value` to the range low..high."""
    return max(low, min(high, value))


class Drivetrain:
    """Gearbox and engine revs: picks the gear from the speed and shifts with a short pause."""

    def __init__(self) -> None:
        self.gear = 1
        self.rpm = IDLE_RPM
        self.power = 0.8  # 0..1, dips while the gear changes
        self.shift_left = 0.0
        self.shifts = 0  # how many gear changes so far

    @property
    def shifting(self) -> bool:
        """True while a gear change is in progress."""
        return self.shift_left > 0

    def gear_rpm(self, speed: float, gear: int) -> float:
        """The revs the wheels force on the engine at this speed in this gear."""
        return IDLE_RPM + (1 - IDLE_RPM) * min(1.1, speed / GEAR_TOPS[gear - 1])

    def update(self, dt: float, speed_ratio: int | float, throttle: int | float) -> float:
        """Advance by dt seconds. `speed_ratio` is 0..1 of top speed, `throttle` the pedal 0..1."""
        speed = clamp(speed_ratio)
        throttle = clamp(throttle)
        if self.shift_left > 0:
            self.shift_left = max(0.0, self.shift_left - dt)
        else:
            if self.gear < len(GEAR_TOPS) and speed / GEAR_TOPS[self.gear - 1] > UPSHIFT_AT:
                self.gear += 1
                self.shift_left = SHIFT_TIME
                self.shifts += 1
            elif self.gear > 1 and speed < GEAR_TOPS[self.gear - 2] * DOWNSHIFT_AT:
                self.gear -= 1
                self.shift_left = SHIFT_TIME * 0.6
                self.shifts += 1
        target = self.gear_rpm(speed, self.gear)
        # pulling away: the clutch slips, so the revs jump up before the car is moving
        launch = IDLE_RPM + 0.40 * throttle * (1 - min(1.0, speed / 0.08))
        target = min(1.0, max(target, launch) + LOAD_REVS * throttle)  # pedal revs it higher
        if self.shifting:
            target -= SHIFT_DIP
        rate = 7.0 if target > self.rpm else 3.5  # revs build quickly and fall back slower
        self.rpm += (target - self.rpm) * (1 - math.exp(-rate * dt))
        power = 0.55 if self.shifting else 0.5 + 0.5 * throttle
        self.power += (power - self.power) * (1 - math.exp(-12 * dt))
        return self.rpm
