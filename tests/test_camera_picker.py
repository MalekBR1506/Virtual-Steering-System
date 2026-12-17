import threading
import time

import numpy as np
import pygame
import pytest

from game import app as app_module
from game import settings_screen, storage
from tracking import cameras
from tracking.cameras import (CameraInfo, CameraPreview, CameraScanner, choose_camera,
                              device_names, scan)

WEBCAM = CameraInfo(0, "Integrated Webcam")
DROID = CameraInfo(2, "DroidCam Source")
OBS = CameraInfo(3, "OBS Virtual Camera")


# --- which camera to use ----------------------------------------------------------------------

def test_the_saved_camera_is_kept_when_it_still_exists():
    assert choose_camera(2, "DroidCam Source", [WEBCAM, DROID]) == (DROID, None)
    assert choose_camera(0, "", [WEBCAM, DROID]) == (WEBCAM, None)           # an older save


def test_a_missing_camera_falls_back_to_the_first_working_one_with_a_message():
    camera, message = choose_camera(2, "DroidCam Source", [WEBCAM, OBS])
    assert camera == WEBCAM
    assert message == "DroidCam Source is not available - using Integrated Webcam"


def test_a_saved_index_without_a_name_falls_back_by_index():
    camera, message = choose_camera(1, "Camera 1", [WEBCAM])
    assert camera == WEBCAM and message == "Camera 1 is not available - using Integrated Webcam"
    assert choose_camera(1, "Camera 1", [CameraInfo(1, "Camera 1")])[1] is None
    camera, message = choose_camera(5, "", [OBS])
    assert camera == OBS and message.startswith("Camera 5 is not available")


def test_a_camera_is_found_by_name_when_its_number_changed():
    moved = CameraInfo(1, "DroidCam Source")                  # it used to be number 2
    assert choose_camera(2, "DroidCam Source", [WEBCAM, moved]) == (moved, None)


def test_two_cameras_with_the_same_name_keep_their_own_number():
    twins = [CameraInfo(0, "USB Camera"), CameraInfo(1, "USB Camera")]
    assert choose_camera(1, "USB Camera", twins)[0].index == 1
    assert choose_camera(4, "USB Camera", twins)[0].index == 0


def test_no_working_camera_gives_nothing_and_a_message():
    assert choose_camera(0, "Integrated Webcam", []) == (None, "No working camera found")


# --- scanning -----------------------------------------------------------------------------------

def test_scan_lists_only_the_indices_that_open_with_their_names():
    names = lambda: ["Integrated Webcam", "Broken Camera", "DroidCam Source"]  # noqa: E731
    tried = []

    def opener(index):
        tried.append(index)
        return index != 1

    found = scan(opener=opener, names=names)
    assert found == [CameraInfo(0, "Integrated Webcam"), CameraInfo(2, "DroidCam Source")]
    assert tried == [0, 1, 2]                      # only as many as Windows listed devices


def test_scan_without_names_tries_ten_indices_and_calls_them_camera_n():
    tried = []

    def opener(index):
        tried.append(index)
        return index in (0, 4)

    found = scan(opener=opener, names=lambda: [])
    assert found == [CameraInfo(0, "Camera 0"), CameraInfo(4, "Camera 4")]
    assert tried == list(range(10))


def test_scan_reports_each_camera_as_it_is_found_and_fills_in_missing_names():
    seen = []
    found = scan(opener=lambda i: True, names=lambda: ["", "Second"], on_found=seen.append)
    assert [c.name for c in found] == ["Camera 0", "Second"] and seen == found


def test_scan_uses_the_functions_it_finds_at_call_time(monkeypatch):
    monkeypatch.setattr(cameras, "device_names", lambda: ["Only One"])
    monkeypatch.setattr(cameras, "opens", lambda index, backend=None: True)
    assert scan() == [CameraInfo(0, "Only One")]


def test_device_names_are_empty_off_windows_or_without_pygrabber(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setattr(cameras.sys, "platform", "linux")
    assert device_names() == []
    monkeypatch.setattr(cameras.sys, "platform", "win32")
    monkeypatch.setitem(__import__("sys").modules, "pygrabber", None)       # import fails
    assert device_names() == []


def test_background_scanner_does_not_block_and_reports_when_done():
    release = threading.Event()

    def slow():
        release.wait(2)
        return [WEBCAM]

    scanner = CameraScanner(slow)
    assert scanner.start() is True
    assert scanner.scanning and not scanner.finished and scanner.start() is False
    release.set()
    assert scanner.wait()
    assert scanner.cameras == [WEBCAM] and scanner.finished and scanner.generation == 1
    scanner.start()
    scanner.wait()
    assert scanner.generation == 2


def test_a_scan_that_crashes_just_finds_nothing():
    def crash():
        raise OSError("driver")

    scanner = CameraScanner(crash)
    scanner.start()
    scanner.wait()
    assert scanner.cameras == [] and scanner.finished and not scanner.scanning


# --- the live preview ---------------------------------------------------------------------------

class FakeCamera:
    log = []

    def __init__(self, index, width=640, height=480):
        self.index = index
        self.size = (width, height)
        FakeCamera.log.append(("open", index))

    def read(self):
        return np.full((self.size[1], self.size[0], 3), 90, np.uint8)

    def release(self):
        FakeCamera.log.append(("release", self.index))


def wait_for(condition, seconds=3.0):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def preview():
    FakeCamera.log = []
    shown = CameraPreview(open_camera=FakeCamera)
    yield shown
    shown.stop()


def test_preview_delivers_small_pictures_with_the_camera_aspect(preview):
    preview.show(0)
    assert wait_for(lambda: preview.get()[0] is not None)
    frame, failed = preview.get()
    assert frame.shape == (240, 320, 3) and not failed


def test_switching_camera_lets_go_of_the_old_one_before_opening_the_new_one(preview):
    preview.show(0)
    assert wait_for(lambda: preview.get()[0] is not None)
    preview.show(1)
    assert wait_for(lambda: ("open", 1) in FakeCamera.log)
    assert FakeCamera.log.index(("release", 0)) < FakeCamera.log.index(("open", 1))


def test_stop_releases_the_camera_so_the_game_can_use_it(preview):
    preview.show(0)
    assert wait_for(lambda: preview.get()[0] is not None)
    preview.stop()
    assert preview.wait_released(3.0)
    assert ("release", 0) in FakeCamera.log


def test_preview_reports_a_camera_that_cannot_be_opened():
    def broken(index):
        raise RuntimeError("Could not open webcam")

    shown = CameraPreview(open_camera=broken)
    shown.show(7)
    assert wait_for(lambda: shown.get()[1])
    assert shown.get()[0] is None
    shown.stop()


def test_showing_the_same_camera_again_does_nothing(preview):
    preview.show(0)
    preview.show(0)
    assert wait_for(lambda: preview.get()[0] is not None)
    assert FakeCamera.log.count(("open", 0)) == 1


# --- settings screen ------------------------------------------------------------------------------

class RecordingPreview:
    def __init__(self):
        self.calls = []

    def show(self, index):
        self.calls.append(("show", index))

    def stop(self):
        self.calls.append(("stop",))

    def get(self):
        return None, False


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def make_screen(found, index=0, name="Integrated Webcam"):
    from game.screens import Backdrop
    from game.theme import Fonts
    pygame.init()
    saved = []
    screen = settings_screen.SettingsScreen(
        Fonts(), Backdrop(), index, "auto", on_change=lambda: saved.append(
            (screen.camera_index, screen.camera_name)),
        camera_name=name, preview=RecordingPreview())
    screen.set_cameras(found)
    return screen, saved


def test_camera_row_only_steps_through_cameras_that_work():
    screen, saved = make_screen([WEBCAM, DROID, OBS])
    assert screen.rows[0].text() == "Integrated Webcam"
    screen.handle_event(key(pygame.K_RIGHT))
    assert (screen.camera_index, screen.rows[0].text()) == (2, "DroidCam Source")
    screen.handle_event(key(pygame.K_RIGHT))
    screen.handle_event(key(pygame.K_RIGHT))                   # wraps round
    assert screen.camera_index == 0
    screen.handle_event(key(pygame.K_LEFT))
    assert screen.camera_index == 3
    assert saved[-1] == (3, "OBS Virtual Camera")              # name saved with the number


def test_the_live_preview_follows_the_selected_camera():
    screen, _ = make_screen([WEBCAM, DROID])
    assert screen.preview.calls[-1] == ("show", 0)
    screen.handle_event(key(pygame.K_RIGHT))
    assert screen.preview.calls[-1] == ("show", 2)


def test_no_cameras_found_and_nothing_to_change():
    screen, saved = make_screen([])
    assert screen.rows[0].text() == "No camera found"
    screen.handle_event(key(pygame.K_RIGHT))
    assert saved == [] and screen.preview.calls[-1] == ("stop",)


def test_long_names_are_shortened():
    screen, _ = make_screen([CameraInfo(0, "A Really Long Webcam Device Name That Goes On")], 0)
    text = screen.rows[0].text()
    assert len(text) <= settings_screen.MAX_NAME and text.endswith("...")


def test_scanning_is_shown_while_the_scan_runs():
    screen, _ = make_screen([])
    screen.scanner = type("S", (), {"scanning": True})()
    assert screen.rows[0].text() == "Scanning..."
    surface = pygame.Surface((960, 720))
    screen.draw(surface)


def test_rescan_button_is_a_menu_action():
    screen, _ = make_screen([WEBCAM])
    labels = [r.label for r in screen.rows]
    screen.index = labels.index("Rescan cameras")
    assert screen.handle_event(key(pygame.K_RETURN)) == settings_screen.RESCAN


def test_settings_screen_draws_with_a_live_frame_and_a_message():
    screen, _ = make_screen([WEBCAM])
    screen.preview.get = lambda: (np.zeros((240, 320, 3), np.uint8), False)
    screen.message = "DroidCam Source is not available - using Integrated Webcam"
    screen.draw(pygame.Surface((960, 720)))


# --- the app ---------------------------------------------------------------------------------

def start_app(monkeypatch, found, saved=None):
    if saved:
        storage.save_camera(saved[0], "auto", name=saved[1])
    monkeypatch.setattr(app_module, "scan", lambda: list(found))
    app = app_module.App()
    app.scanner.wait()
    app.update(0.016)
    return app


def test_saved_camera_is_kept_silently_when_it_still_exists(monkeypatch):
    app = start_app(monkeypatch, [WEBCAM, DROID], saved=(2, "DroidCam Source"))
    assert app.settings_screen.camera_index == 2
    assert app.menu.message == "" and storage.load_camera() == (2, "auto")
    pygame.quit()


def test_missing_saved_camera_switches_to_the_first_working_one_and_says_so(monkeypatch):
    app = start_app(monkeypatch, [WEBCAM, OBS], saved=(2, "DroidCam Source"))
    assert app.settings_screen.camera_index == 0
    assert "DroidCam Source is not available - using Integrated Webcam" in app.menu.message
    assert app.menu.message_time > 0
    assert storage.load_camera() == (0, "auto")
    assert storage.load_camera_name() == "Integrated Webcam"
    pygame.quit()


def test_a_camera_that_moved_is_followed_by_name(monkeypatch):
    app = start_app(monkeypatch, [WEBCAM, CameraInfo(1, "DroidCam Source")],
                    saved=(2, "DroidCam Source"))
    assert app.settings_screen.camera_index == 1 and app.menu.message == ""
    assert storage.load_camera() == (1, "auto")
    pygame.quit()


def test_no_cameras_at_all_keeps_the_saved_choice(monkeypatch):
    app = start_app(monkeypatch, [], saved=(2, "DroidCam Source"))
    assert app.settings_screen.camera_index == 2
    assert storage.load_camera() == (2, "auto")
    assert app.settings_screen.message == "No working camera found"
    pygame.quit()


def test_keyboard_mode_does_not_scan_at_startup(monkeypatch):
    app = start_app(monkeypatch, [WEBCAM])
    assert app.scanner.generation == 1
    monkeypatch.setattr(app_module, "scan", lambda: [])
    other = app_module.App(keyboard=True)
    assert not other.scanner.finished and not other.scanner.scanning
    pygame.quit()


def test_entering_settings_scans_again_and_leaving_lets_go_of_the_camera(monkeypatch):
    app = start_app(monkeypatch, [WEBCAM, DROID])
    app.preview_log = log = []
    shown = RecordingPreview()
    shown.wait_released = lambda timeout=3.0: log.append("wait") or True
    app.camera_preview = app.settings_screen.preview = shown
    for _ in range(4):
        app.handle_event(key(pygame.K_DOWN))
    app.handle_event(key(pygame.K_RETURN))                         # Settings
    assert app.state == app_module.SETTINGS and app.scanner.scanning is not None
    app.scanner.wait()
    app.update(0.016)
    assert app.scanner.generation == 2 and ("show", 0) in shown.calls
    app.handle_event(key(pygame.K_ESCAPE))
    assert app.state == app_module.MENU and shown.calls[-1] == ("stop",) and "wait" in log
    pygame.quit()


def test_rescan_button_finds_a_camera_that_was_plugged_in(monkeypatch):
    found = [WEBCAM]
    monkeypatch.setattr(app_module, "scan", lambda: list(found))
    app = app_module.App()
    app.scanner.wait()
    app.update(0.016)
    app.state = app_module.SETTINGS
    assert [c.name for c in app.settings_screen.cameras] == ["Integrated Webcam"]
    found.append(OBS)                                              # plug in another camera
    screen = app.settings_screen
    screen.index = [r.label for r in screen.rows].index("Rescan cameras")
    app.handle_event(key(pygame.K_RETURN))
    app.scanner.wait()
    app.update(0.016)
    names = [c.name for c in app.settings_screen.cameras]
    assert names == ["Integrated Webcam", "OBS Virtual Camera"]
    app.camera_preview.stop()
    pygame.quit()
