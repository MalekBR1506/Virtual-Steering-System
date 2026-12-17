"""Finding the cameras on this PC: which indices open, what they are called, and which to use.

Opening a camera can take a while (and a missing one is slow to fail), so scanning runs in a
background thread. The choice of camera (`choose_camera`) is plain logic that needs no webcam.
"""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable, Collection
from dataclasses import dataclass

import cv2

MAX_INDEX = 10  # indices 0..9 are tried


@dataclass(frozen=True)
class CameraInfo:
    """A camera that opened: its index and name."""

    index: int
    name: str  # the device name, or "Camera N" when Windows does not tell us


def fallback_name(index: int) -> str:
    """The name used when the device name is unknown."""
    return f"Camera {index}"


def device_names() -> list[str]:
    """The DirectShow device names in the order OpenCV numbers them, or [] if unavailable."""
    if not sys.platform.startswith("win"):
        return []
    try:
        import comtypes
        from pygrabber.dshow_graph import FilterGraph
    except Exception:  # pygrabber is optional
        return []
    try:
        comtypes.CoInitialize()  # COM must be set up in every thread that uses it
    except OSError:
        pass
    try:
        return [str(name) for name in FilterGraph().get_input_devices()]
    except Exception:  # a driver or COM problem: just fall back to "Camera N"
        return []


def opens(index: int, backend: int | None = None) -> bool:
    """True if camera `index` can be opened right now."""
    capture = cv2.VideoCapture(index, backend) if backend else _open_default(index)
    try:
        return bool(capture.isOpened())
    finally:
        capture.release()


def _open_default(index: int) -> cv2.VideoCapture:
    if sys.platform.startswith("win"):
        capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if capture.isOpened():
            return capture
        capture.release()
    return cv2.VideoCapture(index)


def scan(
    opener: Callable[[int], bool] | None = None,
    names: Callable[[], list[str]] | None = None,
    max_index: int = MAX_INDEX,
    on_found: Callable[[CameraInfo], None] | None = None,
    skip: Collection[int] = (),
) -> list[CameraInfo]:
    """Return the cameras that open, with their names.

    When Windows gave us the device names, only that many indices are tried; without names the
    scan stops at the first index that does not open. Indices in `skip` are already open in
    this app: they are listed without being probed again. `on_found` is called with each
    camera as it is found.
    """
    opener = opener or opens  # looked up now, so tests can replace them
    known = list(names() if names else device_names())
    count = len(known) if known else max_index
    found = []
    for index in range(min(count, max_index)):
        if index not in skip and not opener(index):
            if known:
                continue
            break
        name = known[index] if index < len(known) and known[index] else fallback_name(index)
        info = CameraInfo(index, name)
        found.append(info)
        if on_found:
            on_found(info)
    return found


def choose_camera(
    saved_index: int, saved_name: str, cameras: list[CameraInfo]
) -> tuple[CameraInfo | None, str | None]:
    """Pick the camera to use: the saved one if it still exists, else the first that works.

    Returns (camera or None, message or None). The saved camera is found by name first, because
    the numbers can change when a camera is plugged in or removed, then by index.
    """
    if not cameras:
        return None, "No working camera found"
    if saved_name and not saved_name.startswith("Camera "):
        same_name = [c for c in cameras if c.name == saved_name]
        if same_name:
            exact = [c for c in same_name if c.index == saved_index]
            return (exact or same_name)[0], None
    else:
        for camera in cameras:
            if camera.index == saved_index:
                return camera, None
    first = cameras[0]
    wanted = saved_name or fallback_name(saved_index)
    return first, f"{wanted} is not available - using {first.name}"


class CameraScanner:
    """Runs `scan` in a background thread. Poll `done` and read `cameras`."""

    def __init__(self, scan_function: Callable[[], list[CameraInfo]] | None = None) -> None:
        self.scan_function = scan_function or (lambda: scan())
        self.cameras: list[CameraInfo] = []
        self.scanning = False
        self.finished = False  # True once a scan has completed
        self.generation = 0  # increases every time a scan completes
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def start(self) -> bool:
        """Begin a scan unless one is running. Returns True if one was started."""
        with self._lock:
            if self.scanning:
                return False
            self.scanning = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="camera-scan")
        self._thread.start()
        return True

    def _run(self) -> None:
        try:
            found = self.scan_function()
        except Exception:
            found = []
        with self._lock:
            self.cameras = list(found)
            self.scanning = False
            self.finished = True
            self.generation += 1

    def wait(self, timeout: float = 10.0) -> bool:
        """Block until the running scan ends (used by tests)."""
        deadline = time.time() + timeout
        while self.scanning and time.time() < deadline:
            time.sleep(0.005)
        return not self.scanning
