"""What the player is doing this frame: hands in front of the camera, or the keyboard."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

from virtual_steering.game import settings as s
from virtual_steering.steering.throttle import BRAKE, KeyboardThrottle

if TYPE_CHECKING:
    from virtual_steering.datatypes import Frame
    from virtual_steering.runtime.hand_controller import HandController


@dataclass
class Reading:
    """What the player did this frame."""

    steer: float
    throttle: float
    hands_lost: bool
    ready: bool  # False while the camera is still starting
    angle: float  # steering wheel angle for the HUD, in degrees
    gesture: str
    preview: Frame | None = None  # latest camera picture (RGB array) or None


def keyboard_controls(keys: pygame.key.ScancodeWrapper) -> tuple[float, bool, bool, bool]:
    """(steer, up, down, brake): Up and Down act like raising and lowering the hands."""
    steer = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
    return steer, bool(keys[pygame.K_UP]), bool(keys[pygame.K_DOWN]), bool(keys[pygame.K_SPACE])


class PlayerInput:
    """Reads the hand controller when there is one, the keyboard otherwise."""

    def __init__(self) -> None:
        self.throttle = KeyboardThrottle()

    def reset(self) -> None:
        """Forget the keyboard throttle."""
        self.throttle.reset()

    def read(self, controller: HandController | None, steer_now: float, dt: float) -> Reading:
        """The current Reading. `steer_now` is the car's steering, shown as the wheel angle."""
        if controller:
            controls, preview = controller.get()
            return Reading(
                controls.steer,
                controls.throttle,
                controls.hands_lost,
                preview is not None,
                controls.angle,
                controls.gesture,
                preview,
            )
        steer, up, down, brake = keyboard_controls(pygame.key.get_pressed())
        throttle = self.throttle.update(dt, up, down)
        return Reading(
            steer,
            BRAKE if brake else throttle,
            False,
            True,
            steer_now * s.KEYBOARD_WHEEL_ANGLE,
            "KEYS",
        )
