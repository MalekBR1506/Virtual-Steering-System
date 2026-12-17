"""Virtual Xbox 360 controller driven by the hand controls (Windows, needs ViGEmBus)."""
import sys

from virtual_steering.steering.controls import Controls
from virtual_steering.steering.throttle import LIFT_MAX, is_braking

HOLD_TRIGGER = 0.35     # right trigger while the hands are at the neutral height

DRIVER_URL = "https://github.com/nefarius/ViGEmBus/releases"


class GamepadUnavailable(RuntimeError):
    """The virtual controller cannot be created; the message says why and what to do."""


def map_controls(controls):
    """Return (stick_x, left_trigger, right_trigger) for a Controls.

    Steering goes to the left stick, drive to the right trigger and brake to the
    left trigger, the usual layout of racing games. Without hands everything is released.
    """
    if controls.hands_lost:
        return 0.0, 0.0, 0.0
    stick = max(-1.0, min(1.0, controls.steer))
    throttle = controls.throttle
    if is_braking(throttle):
        return stick, 1.0, 0.0
    if throttle >= 0:                      # raised hands: from the hold level up to full
        drive = HOLD_TRIGGER + (1 - HOLD_TRIGGER) * min(1.0, throttle)
    else:                                  # lowered hands: ease off towards zero
        drive = HOLD_TRIGGER * max(0.0, 1 + throttle / LIFT_MAX)
    return stick, 0.0, drive


def create_pad():
    """Create the virtual controller or explain why that is not possible."""
    if not sys.platform.startswith("win"):
        raise GamepadUnavailable("Gamepad mode only works on Windows")
    try:
        import vgamepad
    except ImportError:
        raise GamepadUnavailable("vgamepad is not installed (pip install vgamepad)") from None
    try:
        return vgamepad.VX360Gamepad()
    except Exception:
        raise GamepadUnavailable(
            f"ViGEmBus driver not found - install it from {DRIVER_URL}") from None


class GamepadOutput:
    """Plugs in a virtual controller and keeps it in step with the hand controls."""

    def __init__(self, pad=None):
        self.pad = pad if pad is not None else create_pad()
        self.state = (0.0, 0.0, 0.0)
        self.send(Controls(hands_lost=True))

    def send(self, controls):
        """Update the virtual controller. Returns (stick_x, left_trigger, right_trigger)."""
        stick, left, right = self.state = map_controls(controls)
        self.pad.left_joystick_float(x_value_float=stick, y_value_float=0.0)
        self.pad.left_trigger_float(value_float=left)
        self.pad.right_trigger_float(value_float=right)
        self.pad.update()
        return self.state

    def close(self):
        """Release everything and unplug the controller."""
        if self.pad is None:
            return
        self.pad.reset()
        self.pad.update()
        self.pad = None
