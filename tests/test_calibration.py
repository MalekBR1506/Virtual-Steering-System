import math

import pygame
import pytest

from virtual_steering.game import app as app_module
from virtual_steering.game import screens, storage
from virtual_steering.steering.angle import SteeringController, hand_distance, steering_angle
from virtual_steering.steering.controls import Controls
from virtual_steering.steering.calibration import (
    HOLD_STILL,
    SHOW_HANDS,
    STEADY,
    TOO_CLOSE,
    Calibration,
    Calibrator,
)
from virtual_steering.tracking.hand_tracker import Hands
from virtual_steering.tracking.framing import NO_HANDS, Framing
from virtual_steering.tracking.pipeline import Stats


def hand(cx, cy):
    return [(cx, cy)] * 21


def hands_at(angle_deg, gap=0.5, aspect=4 / 3):
    """Two hands `gap` apart (image heights) whose line is tilted by angle_deg."""
    dx = math.cos(math.radians(angle_deg)) * gap / aspect
    dy = math.sin(math.radians(angle_deg)) * gap
    return Hands(left=hand(0.5 - dx / 2, 0.5 - dy / 2), right=hand(0.5 + dx / 2, 0.5 + dy / 2))


def run(calibrator, hands, seconds, fps=30):
    for _ in range(int(seconds * fps)):
        calibrator.update(hands, 1 / fps)


def test_helpers_match_the_geometry():
    h = hands_at(10, gap=0.5)
    assert steering_angle(h.left, h.right) == pytest.approx(10, abs=0.01)
    assert hand_distance(h.left, h.right) == pytest.approx(0.5, abs=0.001)


def test_calibration_completes_after_two_seconds_and_measures_the_pose():
    c = Calibrator()
    run(c, hands_at(6, gap=0.45), 1.0)
    assert 0.4 < c.progress < 0.6 and not c.done and c.message == HOLD_STILL
    run(c, hands_at(6, gap=0.45), 1.2)
    assert c.done and c.progress == 1.0
    assert c.result.neutral_angle == pytest.approx(6, abs=0.1)
    assert c.result.hand_distance == pytest.approx(0.45, abs=0.01)


def test_losing_the_hands_restarts_the_timer():
    c = Calibrator()
    run(c, hands_at(0), 1.5)
    c.update(Hands(), 0.033)
    assert c.progress == 0 and c.message == SHOW_HANDS
    run(c, hands_at(0), 1.0)
    assert not c.done


def test_moving_the_hands_restarts_the_timer():
    c = Calibrator()
    run(c, hands_at(0), 1.5)
    c.update(hands_at(25), 0.033)
    assert c.message == STEADY and c.progress < 0.1


def test_hands_too_close_do_not_count():
    c = Calibrator()
    run(c, hands_at(0, gap=0.05), 3.0)
    assert not c.done and c.message == TOO_CLOSE


def test_neutral_angle_becomes_straight():
    controller = SteeringController(alpha=1.0)
    tilted = hands_at(8)
    assert controller.update(tilted.left, tilted.right) > 0     # without calibration: steers
    controller.set_calibration(Calibration(neutral_angle=8, hand_distance=0.5))
    assert controller.update(tilted.left, tilted.right) == 0
    assert controller.angle == pytest.approx(0, abs=0.01)
    more = hands_at(28)
    assert controller.update(more.left, more.right) > 0.25       # tilting further still steers
    assert controller.angle == pytest.approx(20, abs=0.1)
    left = hands_at(-12)
    assert controller.update(left.left, left.right) < 0


def test_dead_zone_adapts_to_the_hand_distance():
    controller = SteeringController()
    controller.set_calibration(Calibration(0, 0.5))
    assert controller.dead_zone_for(0.5) == pytest.approx(controller.dead_zone)
    assert controller.dead_zone_for(0.25) > controller.dead_zone     # closer: wider
    assert controller.dead_zone_for(1.0) < controller.dead_zone      # further apart: narrower
    assert controller.dead_zone_for(0.01) <= controller.dead_zone * 1.5
    assert SteeringController().dead_zone_for(0.3) == controller.dead_zone   # not calibrated


def test_calibration_is_saved_and_loaded():
    storage.save_calibration(Calibration(3.5, 0.42))
    loaded = storage.load_calibration()
    assert loaded == Calibration(3.5, 0.42)


@pytest.mark.parametrize("data", [None, {}, {"neutral_angle": "x", "hand_distance": 1},
                                  {"neutral_angle": 90, "hand_distance": 0.4},
                                  {"neutral_angle": 1, "hand_distance": 0}])
def test_bad_saved_calibration_is_ignored(data):
    assert Calibration.from_dict(data) is None


def test_saving_one_setting_keeps_the_others():
    storage.save_best(120)
    storage.save_calibration(Calibration(1, 0.4))
    storage.save_muted(True)
    assert storage.load_best() == 120
    assert storage.load_calibration() == Calibration(1, 0.4)
    assert storage.load_muted() is True


class FakeController:
    def __init__(self, hands=None):
        self.hands = hands
        self.error = None
        self.large_preview = False
        self.calibration = None

    def get_framing(self):
        return Framing(NO_HANDS)

    def get_hands(self):
        return self.hands

    def get(self):
        return Controls(), None

    def set_calibration(self, calibration):
        self.calibration = calibration

    def stats(self):
        return Stats()

    def stop(self):
        pass


@pytest.fixture
def fake_camera(monkeypatch):
    camera = FakeController(hands_at(5))
    monkeypatch.setattr(app_module, "start_hand_controller", lambda: camera)
    return camera


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def test_start_shows_calibration_then_the_countdown(fake_camera):
    app = app_module.App()
    app.handle_event(key(pygame.K_RETURN))               # Start
    assert app.state == app_module.CALIBRATE and fake_camera.large_preview
    for _ in range(100):
        app.update(1 / 30)
        app.draw()
    assert app.state == app_module.COUNTDOWN
    assert app.calibration.neutral_angle == pytest.approx(5, abs=0.1)
    assert fake_camera.calibration == app.calibration and not fake_camera.large_preview
    assert storage.load_calibration() == app.calibration     # saved for next time
    pygame.quit()


def test_recalibrate_from_the_menu_returns_to_the_menu(fake_camera):
    app = app_module.App()
    for _ in range(3):
        app.handle_event(key(pygame.K_DOWN))             # Recalibrate
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.CALIBRATE
    for _ in range(100):
        app.update(1 / 30)
    assert app.state == app_module.MENU
    assert app.menu.message == "Calibration saved"
    app.draw()
    pygame.quit()


def test_escape_leaves_calibration_and_enter_skips_only_with_a_saved_one(fake_camera):
    app = app_module.App()
    app.handle_event(key(pygame.K_RETURN))
    app.handle_event(key(pygame.K_RETURN))               # nothing saved yet: cannot skip
    assert app.state == app_module.CALIBRATE
    app.handle_event(key(pygame.K_ESCAPE))
    assert app.state == app_module.MENU

    storage.save_calibration(Calibration(2, 0.4))
    app = app_module.App()
    app.handle_event(key(pygame.K_RETURN))
    app.handle_event(key(pygame.K_RETURN))               # skip: uses the saved calibration
    assert app.state == app_module.COUNTDOWN
    assert fake_camera.calibration == Calibration(2, 0.4)
    pygame.quit()


def test_camera_error_during_calibration_falls_back_to_the_keyboard(fake_camera):
    fake_camera.error = "No camera"
    app = app_module.App()
    app.handle_event(key(pygame.K_RETURN))
    app.update(0.016)
    assert app.state == app_module.COUNTDOWN and app.controller is None
    assert "keyboard" in app.notice
    pygame.quit()


def test_calibration_screen_draws_in_every_stage():
    pygame.init()
    surface = pygame.display.set_mode((960, 720))
    from virtual_steering.game.theme import Fonts
    screen = screens.CalibrationScreen(Fonts(), screens.Backdrop())
    c = Calibrator()
    for hands in (None, hands_at(0), hands_at(0)):
        c.update(hands, 0.5)
        screen.draw(surface, c, None, can_skip=True)
    run(c, hands_at(0), 3)
    screen.draw(surface, c, None, can_skip=False)
    pygame.quit()
