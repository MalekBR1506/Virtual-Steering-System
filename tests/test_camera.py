import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402
import pytest  # noqa: E402

from virtual_steering.game import app as app_module  # noqa: E402
from virtual_steering.game import settings_screen, storage  # noqa: E402
from virtual_steering.game.preview import draw_preview, draw_status  # noqa: E402
from virtual_steering.steering.controls import Controls  # noqa: E402
from virtual_steering.tracking import framing  # noqa: E402
from virtual_steering.tracking.cameras import CameraInfo  # noqa: E402
from virtual_steering.runtime.hand_controller import HandController  # noqa: E402
from virtual_steering.tracking.hand_tracker import Hands  # noqa: E402
from virtual_steering.tracking.webcam import (  # noqa: E402
    RESOLUTIONS,
    Webcam,
    parse_resolution,
    resolution_text,
)


class FakeCapture:
    """A camera that supports some modes; asking for another gives the closest lower one."""

    def __init__(self, modes, opened=True):
        self.modes = sorted(modes)
        self.opened = opened
        self.size = self.modes[0]
        self.requests = []

    def isOpened(self):
        return self.opened

    def set(self, prop, value):
        if prop == cv2.CAP_PROP_FRAME_WIDTH:
            self.requests.append(value)
            fitting = [m for m in self.modes if m[0] <= value] or self.modes[:1]
            self.size = fitting[-1]
        return True

    def get(self, prop):
        return self.size[0] if prop == cv2.CAP_PROP_FRAME_WIDTH else self.size[1]

    def read(self):
        return True, np.zeros((self.size[1], self.size[0], 3), np.uint8)

    def release(self):
        self.opened = False


def webcam(modes, resolution=None):
    return Webcam(0, resolution, capture=FakeCapture(modes))


def test_auto_picks_the_widest_native_mode():
    assert webcam([(640, 480), (1280, 720), (1920, 1080)]).size == (1280, 720)   # HD is the cap
    assert webcam([(640, 480), (1280, 720)]).size == (1280, 720)


def test_auto_falls_back_to_what_the_camera_can_do():
    assert webcam([(640, 480)]).size == (640, 480)
    assert webcam([(320, 240)]).size == (320, 240)     # even below the usual modes


def test_chosen_resolution_is_used_when_available_else_the_best_effort():
    modes = [(640, 480), (1280, 720), (1920, 1080)]
    assert webcam(modes, (1280, 720)).size == (1280, 720)
    assert webcam([(640, 480), (1280, 720)], (1920, 1080)).size == (1280, 720)
    assert [label for label, _ in RESOLUTIONS] == ["Auto", "1280x720", "640x480"]


def test_the_camera_is_asked_for_30_fps_and_no_frame_queue():
    props = []

    class Recording(FakeCapture):
        def set(self, prop, value):
            props.append((prop, value))
            return super().set(prop, value)

    Webcam(0, None, capture=Recording([(1280, 720)]))
    assert (cv2.CAP_PROP_FPS, 30) in props and (cv2.CAP_PROP_BUFFERSIZE, 1) in props


def test_frames_are_mirrored_but_never_cropped():
    cam = webcam([(1280, 720)])
    frame = cam.read()
    assert frame.shape == (720, 1280, 3)


def test_missing_camera_raises_a_readable_error():
    with pytest.raises(RuntimeError, match="Could not open webcam 3"):
        Webcam(3, None, capture=FakeCapture([(640, 480)], opened=False))


def test_resolution_text_round_trip():
    assert parse_resolution("1280x720") == (1280, 720)
    assert parse_resolution("auto") is None
    assert parse_resolution("garbage") is None
    assert parse_resolution("0x0") is None
    assert resolution_text(None) == "auto"
    assert resolution_text((1920, 1080)) == "1920x1080"


def test_camera_settings_are_saved_and_survive_bad_data(tmp_path):
    assert storage.load_camera() == (0, "auto")
    storage.save_camera(2, "1280x720")
    assert storage.load_camera() == (2, "1280x720")
    storage.update_data(camera_index="x", resolution=5)
    assert storage.load_camera() == (0, "auto")


# --- the picture fed to MediaPipe -----------------------------------------------------

class WideCamera:
    size = (1920, 1080)

    def read(self):
        return np.zeros((1080, 1920, 3), np.uint8)

    def release(self):
        pass


class RecordingTracker:
    def __init__(self):
        self.shapes = []

    def detect(self, frame, timestamp_ms):
        self.shapes.append(frame.shape)
        return Hands()

    def close(self):
        pass


def test_tracking_gets_the_full_frame_and_the_preview_keeps_the_aspect_ratio():
    tracker = RecordingTracker()
    controller = HandController(camera_factory=lambda i, r=None: WideCamera(),
                                tracker_factory=lambda: tracker)
    controller.preview_width = 480
    controller.start()
    import time
    deadline = time.time() + 3
    while time.time() < deadline and controller.get()[1] is None:
        time.sleep(0.01)
    preview = controller.get()[1]
    controller.stop()
    assert tracker.shapes and set(tracker.shapes) == {(360, 640, 3)}     # shrunk for MediaPipe
    assert preview.shape == (270, 480, 3)                                # 16:9 stays 16:9
    assert controller.camera_size == (1920, 1080)


# --- framing guide ----------------------------------------------------------------------

def hand(cx, cy, size=0.2):
    """21 points spread over a square of `size` (fraction of the picture height) around (cx, cy)."""
    return [(cx + (i % 5 - 2) * size / 5, cy + (i // 5 - 2) * size / 5) for i in range(21)]


def test_good_when_both_hands_are_fully_visible():
    result = framing.assess(Hands(left=hand(0.3, 0.5), right=hand(0.7, 0.5)), 16 / 9)
    assert result.good and result.left_ok and result.right_ok
    assert result.message == "Good position"


def test_no_hands_and_one_hand_ask_for_both():
    assert framing.assess(Hands()).status == framing.NO_HANDS
    one = framing.assess(Hands(left=hand(0.3, 0.5)))
    assert one.status == framing.ONE_HAND and one.message == "Show both hands"
    assert framing.assess(None).status == framing.NO_HANDS


@pytest.mark.parametrize("cx, cy", [(0.02, 0.5), (0.98, 0.5), (0.3, 0.01), (0.3, 0.99)])
def test_move_back_when_a_hand_touches_the_edge(cx, cy):
    result = framing.assess(Hands(left=hand(cx, cy, 0.1), right=hand(0.7, 0.5)), 16 / 9)
    assert result.status == framing.EDGE and result.warning
    assert "Move back" in result.message


def test_move_back_when_hands_are_too_close_to_the_camera():
    result = framing.assess(Hands(left=hand(0.3, 0.5, 0.7), right=hand(0.7, 0.5, 0.7)), 4 / 3)
    assert result.status == framing.CLOSE and "too close" in result.message


# --- drawing ------------------------------------------------------------------------------

def test_preview_keeps_the_picture_size_and_returns_its_rectangle():
    pygame.init()
    surface = pygame.Surface((960, 720))
    rect = draw_preview(surface, np.zeros((180, 320, 3), np.uint8))
    assert rect.size == (320, 180) and rect.right == 960 - 10
    assert draw_preview(surface, None) is None


@pytest.mark.parametrize("status", [framing.GOOD, framing.EDGE, framing.CLOSE, framing.NO_HANDS])
def test_status_pill_draws_for_every_state(status):
    pygame.init()
    surface = pygame.Surface((960, 720))
    pill = draw_status(surface, pygame.font.Font(None, 22), framing.Framing(status), (950, 200))
    assert pill.right == 950 and pill.width > 100


# --- app ----------------------------------------------------------------------------------

class FakeController:
    def __init__(self):
        self.error = None
        self.large_preview = False
        self.preview_width = 320

    def get(self):
        return Controls(), np.zeros((180, 320, 3), np.uint8)

    def get_framing(self):
        return framing.Framing(framing.GOOD, True, True)

    def get_hands(self):
        return Hands()

    def set_calibration(self, calibration):
        pass

    def stats(self):
        from virtual_steering.tracking.pipeline import Stats
        return Stats(camera_size=(1280, 720))

    def stop(self):
        pass


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def test_c_switches_the_preview_size_and_remembers_it(monkeypatch):
    fake = FakeController()
    monkeypatch.setattr(app_module, "start_hand_controller", lambda: fake)
    app = app_module.App()
    app.controller = fake
    app.state = app_module.PLAY
    widths = []
    for _ in range(4):
        app.handle_event(key(pygame.K_c))
        widths.append(fake.preview_width)
        app.update(1 / 60)
        app.draw()
    assert widths == [480, 240, 320, 480]
    assert storage.load_data()["preview_size"] == 1
    assert app_module.App().preview_mode == 1           # restored on the next start
    pygame.quit()


def test_buttons_move_below_the_camera_picture():
    app = app_module.App()
    app.controller = FakeController()
    app.preview = np.zeros((270, 480, 3), np.uint8)
    app.state = app_module.PLAY
    app.draw()
    assert app.hud_buttons[0].rect.y > 10 + 270
    pygame.quit()


def test_settings_screen_changes_camera_and_resolution_and_saves(monkeypatch):
    found = [CameraInfo(0, "Integrated Webcam"), CameraInfo(1, "DroidCam Source")]
    monkeypatch.setattr(app_module, "scan", lambda skip=(): found)
    app = app_module.App()
    app.scanner.wait()
    app.update(0.1)
    app.state = app_module.SETTINGS
    app.handle_event(key(pygame.K_RIGHT))                # the second camera
    app.handle_event(key(pygame.K_DOWN))
    app.handle_event(key(pygame.K_RIGHT))                # resolution 1280x720
    assert storage.load_camera() == (1, "1280x720")
    assert storage.load_camera_name() == "DroidCam Source"
    app.update(0.1)
    app.draw()
    app.handle_event(key(pygame.K_LEFT))
    app.handle_event(key(pygame.K_LEFT))                 # wraps round to 640x480
    assert storage.load_camera() == (1, "640x480")
    app.handle_event(key(pygame.K_ESCAPE))
    assert app.state == app_module.MENU
    assert app_module.App().settings_screen.camera_index == 1   # remembered
    pygame.quit()


def test_menu_opens_settings_and_check_starts_the_camera(monkeypatch):
    fake = FakeController()
    monkeypatch.setattr(app_module, "start_hand_controller", lambda: fake)
    app = app_module.App()
    for _ in range(5):
        app.handle_event(key(pygame.K_DOWN))             # Settings
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.SETTINGS
    for _ in range(3):
        app.handle_event(key(pygame.K_DOWN))             # Check the picture
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.CALIBRATE and app.after_calibration == "menu"
    pygame.quit()


def test_settings_screen_names():
    assert settings_screen.BACK != settings_screen.CHECK
