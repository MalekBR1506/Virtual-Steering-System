"""What the player is doing this frame: hands in front of the camera, or the keyboard."""
from dataclasses import dataclass

import pygame

from virtual_steering.game import settings as s
from virtual_steering.steering.throttle import BRAKE, KeyboardThrottle


@dataclass
class Reading:
    steer: float
    throttle: float
    hands_lost: bool
    ready: bool            # False while the camera is still starting
    angle: float           # steering wheel angle for the HUD, in degrees
    gesture: str
    preview: object = None   # latest camera picture (RGB array) or None


def keyboard_controls(keys):
    """(steer, up, down, brake): Up and Down act like raising and lowering the hands."""
    steer = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
    return steer, bool(keys[pygame.K_UP]), bool(keys[pygame.K_DOWN]), bool(keys[pygame.K_SPACE])


class PlayerInput:
    """Reads the hand controller when there is one, the keyboard otherwise."""

    def __init__(self):
        self.throttle = KeyboardThrottle()

    def reset(self):
        self.throttle.reset()

    def read(self, controller, steer_now, dt):
        """The current Reading. `steer_now` is the car's steering, shown as the wheel angle."""
        if controller:
            controls, preview = controller.get()
            return Reading(controls.steer, controls.throttle, controls.hands_lost,
                           preview is not None, controls.angle, controls.gesture, preview)
        steer, up, down, brake = keyboard_controls(pygame.key.get_pressed())
        throttle = self.throttle.update(dt, up, down)
        return Reading(steer, BRAKE if brake else throttle, False, True,
                       steer_now * s.KEYBOARD_WHEEL_ANGLE, "KEYS")
