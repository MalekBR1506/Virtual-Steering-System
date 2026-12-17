"""One camera and one hand tracker for the whole session.

Opening a webcam takes seconds, so the app starts it once in the background and every screen
(calibration, settings preview, race, gamepad mode) reuses it. It is only restarted when the
chosen camera or resolution changes, or when it has failed.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Hashable
from typing import Any, Protocol

from virtual_steering.datatypes import Frame


class Controller(Protocol):
    """What the camera service needs from a running hand controller."""

    error: str | None
    camera_index: int
    tracking: bool

    def get(self) -> tuple[Any, Frame | None]:
        """The latest controls and the camera picture."""

    def wait_opened(self, timeout: float = 5.0) -> bool:
        """Wait until the camera is open (or failed)."""

    def stop(self) -> None:
        """Stop and release the camera."""


class CameraService:
    """Owns the single running HandController.

    `factory` starts and returns a controller; `acquire(key)` hands out the running one, or
    starts a new one when `key` (the camera and resolution wanted) changed.
    """

    def __init__(self, factory: Callable[[], Controller]) -> None:
        self._factory = factory
        self._controller: Controller | None = None
        self._key: Hashable | None = None
        self._lock = threading.Lock()

    @property
    def controller(self) -> Controller | None:
        """The running controller, if any."""
        return self._controller

    @property
    def key(self) -> Hashable | None:
        """The setup the running controller was started for."""
        return self._key

    def acquire(self, key: Hashable) -> Controller:
        """The controller for `key`; it is restarted only if the key changed or it failed."""
        with self._lock:
            current = self._controller
            if current is not None and key == self._key and not getattr(current, "error", None):
                return current
            self._stop_locked()
            self._controller = self._factory()
            self._key = key
            return self._controller

    def wait_opened(self, timeout: float = 5.0) -> bool:
        """Wait until the camera has been opened (or failed to), so that nothing else probes it."""
        current = self._controller
        wait = getattr(current, "wait_opened", None)
        return bool(wait(timeout)) if wait else True

    def open_index(self) -> int | None:
        """The camera index that is open right now, or None."""
        current = self._controller
        if current is None or getattr(current, "error", None):
            return None
        index: int | None = getattr(current, "camera_index", None)
        return index

    def stop(self) -> None:
        """Stop the controller."""
        with self._lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        if self._controller is not None:
            self._controller.stop()
        self._controller = None
        self._key = None


class ServicePreview:
    """The settings screen's live camera picture, taken from the shared camera."""

    def __init__(self, use_camera: Callable[[], Controller]) -> None:
        self._use_camera = use_camera  # () -> controller that is running, tracking off
        self._controller: Controller | None = None

    def show(self, index: int) -> None:
        """Show the picture of camera `index`."""
        self._controller = self._use_camera()

    def stop(self) -> None:
        """Stop showing the picture."""
        self._controller = None

    def get(self) -> tuple[Frame | None, bool]:
        """(latest RGB picture or None, True if the camera could not be started)."""
        controller = self._controller
        if controller is None:
            return None, False
        if getattr(controller, "error", None):
            return None, True
        return controller.get()[1], False
