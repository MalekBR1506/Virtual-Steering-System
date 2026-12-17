"""Finding the cameras on this PC: which indices open, what they are called, and which to use.

Opening a camera can take a while (and a missing one is slow to fail), so scanning runs in a
background thread. The choice of camera (`choose_camera`) is plain logic that needs no webcam.
"""
import sys
import threading
import time
from dataclasses import dataclass

import cv2

MAX_INDEX = 10          # indices 0..9 are tried


@dataclass(frozen=True)
class CameraInfo:
    index: int
    name: str           # the device name, or "Camera N" when Windows does not tell us


def fallback_name(index):
    return f"Camera {index}"


def device_names():
    """The DirectShow device names in the order OpenCV numbers them, or [] if unavailable."""
    if not sys.platform.startswith("win"):
        return []
    try:
        import comtypes
        from pygrabber.dshow_graph import FilterGraph
    except Exception:       # pygrabber is optional
        return []
    try:
        comtypes.CoInitialize()          # COM must be set up in every thread that uses it
    except OSError:
        pass
    try:
        return [str(name) for name in FilterGraph().get_input_devices()]
    except Exception:       # a driver or COM problem: just fall back to "Camera N"
        return []


def opens(index, backend=None):
    """True if camera `index` can be opened right now."""
    capture = cv2.VideoCapture(index, backend) if backend else _open_default(index)
    try:
        return bool(capture.isOpened())
    finally:
        capture.release()


def _open_default(index):
    if sys.platform.startswith("win"):
        capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if capture.isOpened():
            return capture
        capture.release()
    return cv2.VideoCapture(index)


def scan(opener=None, names=None, max_index=MAX_INDEX, on_found=None):
    """Return the cameras that open, with their names.

    When Windows gave us the device names, only that many indices are tried: a missing
    index would just be slow to fail. `on_found` is called with each camera as it is found.
    """
    opener = opener or opens                 # looked up now, so tests can replace them
    known = list(names() if names else device_names())
    count = len(known) if known else max_index
    found = []
    for index in range(min(count, max_index)):
        if not opener(index):
            continue
        name = known[index] if index < len(known) and known[index] else fallback_name(index)
        info = CameraInfo(index, name)
        found.append(info)
        if on_found:
            on_found(info)
    return found


def choose_camera(saved_index, saved_name, cameras):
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

    def __init__(self, scan_function=None):
        self.scan_function = scan_function or (lambda: scan())
        self.cameras = []
        self.scanning = False
        self.finished = False      # True once a scan has completed
        self.generation = 0        # increases every time a scan completes
        self._thread = None
        self._lock = threading.Lock()

    def start(self):
        """Begin a scan unless one is running. Returns True if one was started."""
        with self._lock:
            if self.scanning:
                return False
            self.scanning = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="camera-scan")
        self._thread.start()
        return True

    def _run(self):
        try:
            found = self.scan_function()
        except Exception:
            found = []
        with self._lock:
            self.cameras = list(found)
            self.scanning = False
            self.finished = True
            self.generation += 1

    def wait(self, timeout=10.0):
        """Block until the running scan ends (used by tests)."""
        deadline = time.time() + timeout
        while self.scanning and time.time() < deadline:
            time.sleep(0.005)
        return not self.scanning


class CameraPreview:
    """Shows what one camera sees, for the settings screen. Runs in a background thread.

    `show(index)` switches camera without blocking; `stop()` lets go of the camera so the game
    can use it. `frame` is the latest small RGB picture (or None), `failed` is set when the
    camera could not be opened.
    """

    WIDTH = 320

    def __init__(self, open_camera=None):
        self.open_camera = open_camera or _open_for_preview
        self.index = None
        self.frame = None
        self.failed = False
        self._stop = None
        self._released = None
        self._lock = threading.Lock()

    def show(self, index):
        if index == self.index and self._stop is not None and not self._stop.is_set():
            return
        self.stop()
        with self._lock:
            self.frame, self.failed = None, False
        self.index = index
        stop, released, previous = threading.Event(), threading.Event(), self._released
        self._stop, self._released = stop, released
        threading.Thread(target=self._run, args=(index, stop, released, previous),
                         daemon=True, name="camera-preview").start()

    def stop(self):
        if self._stop is not None:
            self._stop.set()
        self.index = None

    def get(self):
        with self._lock:
            return self.frame, self.failed

    def wait_released(self, timeout=3.0):
        """Wait until the camera is let go of (so something else can open it)."""
        released = self._released
        return True if released is None else released.wait(timeout)

    def _run(self, index, stop, released, previous):
        camera = None
        try:
            if previous is not None:
                previous.wait(3.0)         # the old camera must be let go of first
            if stop.is_set():
                return
            camera = self.open_camera(index)
            while not stop.is_set():
                image = camera.read()
                if image is None:
                    time.sleep(0.02)
                    continue
                h, w = image.shape[:2]
                small = cv2.resize(image, (self.WIDTH, max(1, round(self.WIDTH * h / w))),
                                   interpolation=cv2.INTER_AREA)
                rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                with self._lock:
                    if not stop.is_set():
                        self.frame = rgb
                time.sleep(0.03)
        except Exception:
            with self._lock:
                if not stop.is_set():
                    self.failed = True
        finally:
            if camera is not None:
                camera.release()
            released.set()


def _open_for_preview(index):
    from tracking.webcam import Webcam
    return Webcam(index, (640, 480))
