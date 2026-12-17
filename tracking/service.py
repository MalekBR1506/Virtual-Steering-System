"""One camera and one hand tracker for the whole session.

Opening a webcam takes seconds, so the app starts it once in the background and every screen
(calibration, settings preview, race, gamepad mode) reuses it. It is only restarted when the
chosen camera or resolution changes, or when it has failed.
"""
import threading


class CameraService:
    """Owns the single running HandController.

    `factory` starts and returns a controller; `acquire(key)` hands out the running one, or
    starts a new one when `key` (the camera and resolution wanted) changed.
    """

    def __init__(self, factory):
        self._factory = factory
        self._controller = None
        self._key = None
        self._lock = threading.Lock()

    @property
    def controller(self):
        return self._controller

    @property
    def key(self):
        return self._key

    def acquire(self, key):
        with self._lock:
            current = self._controller
            if current is not None and key == self._key and not getattr(current, "error", None):
                return current
            self._stop_locked()
            self._controller = self._factory()
            self._key = key
            return self._controller

    def wait_opened(self, timeout=5.0):
        """Wait until the camera has been opened (or failed to), so that nothing else probes it."""
        current = self._controller
        wait = getattr(current, "wait_opened", None)
        return wait(timeout) if wait else True

    def open_index(self):
        """The camera index that is open right now, or None."""
        current = self._controller
        if current is None or getattr(current, "error", None):
            return None
        return getattr(current, "camera_index", None)

    def stop(self):
        with self._lock:
            self._stop_locked()

    def _stop_locked(self):
        if self._controller is not None:
            self._controller.stop()
        self._controller = None
        self._key = None


class ServicePreview:
    """The settings screen's live camera picture, taken from the shared camera."""

    def __init__(self, use_camera):
        self._use_camera = use_camera     # () -> controller that is running, tracking off
        self._controller = None

    def show(self, index):
        self._controller = self._use_camera()

    def stop(self):
        self._controller = None

    def get(self):
        """(latest RGB picture or None, True if the camera could not be started)."""
        controller = self._controller
        if controller is None:
            return None, False
        if getattr(controller, "error", None):
            return None, True
        return controller.get()[1], False
