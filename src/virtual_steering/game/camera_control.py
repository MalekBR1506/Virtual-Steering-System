"""The app's side of the shared camera: starting it, scanning for cameras, picking one."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from virtual_steering.game import storage
from virtual_steering.game.settings_screen import SettingsScreen
from virtual_steering.tracking.cameras import CameraScanner, choose_camera
from virtual_steering.tracking.service import CameraService, ServicePreview


class CameraControl:
    """Owns the shared camera service, its settings preview and the background camera scan.

    `start_controller()` starts a hand controller, `scan(skip)` lists the working cameras and
    `key()` says which camera setup is wanted (the camera is restarted when it changes).
    """

    def __init__(
        self, start_controller: Callable[[], Any], scan: Callable[..., Any], key: Callable[[], Any]
    ) -> None:
        self._scan = scan
        self._key = key
        self.service = CameraService(start_controller)
        self.preview = ServicePreview(self.show_picture)
        self.scanner = CameraScanner(self.scan_cameras)
        self.scans_seen = 0

    def use(self, tracking: bool) -> Any:
        """The shared camera, started if needed. `tracking` turns hand tracking on or off."""
        controller = self.service.acquire(self._key())
        controller.tracking = tracking
        return controller

    def show_picture(self) -> Any:
        """The camera with tracking off: the picture only (menu and settings)."""
        return self.use(False)

    def scan_cameras(self) -> Any:
        """Runs in the scanner thread: list the cameras without touching the open one."""
        self.service.wait_opened()  # never probe a camera while it is being opened
        open_index = self.service.open_index()
        return self._scan(() if open_index is None else (open_index,))

    def rescan(self, screen: SettingsScreen) -> None:
        """Forget the listed cameras and scan again."""
        screen.message = ""
        screen.cameras = []
        self.scanner.start()

    def check_scan(self, screen: SettingsScreen) -> str:
        """When a scan has finished, list the cameras on the settings screen.

        Switches to the first working camera if the saved one is gone. Returns the message to
        show the player about that, or "".
        """
        if self.scanner.generation == self.scans_seen:
            return ""
        self.scans_seen = self.scanner.generation
        cameras = self.scanner.cameras
        warning = ""
        if cameras:
            chosen, message = choose_camera(screen.camera_index, screen.camera_name, cameras)
            assert chosen is not None
            screen.select(chosen)
            if message:
                storage.save_camera(chosen.index, screen.resolution, name=chosen.name)
                screen.message = warning = message
            elif (chosen.index, chosen.name) != (
                storage.load_camera()[0],
                storage.load_camera_name(),
            ):
                storage.save_camera(chosen.index, screen.resolution, name=chosen.name)
        else:
            screen.message = "No working camera found"
        screen.set_cameras(cameras)
        return warning

    def stop(self) -> None:
        """Stop the camera and the scan."""
        self.service.stop()
