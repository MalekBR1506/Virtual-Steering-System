import pygame
import pytest

from virtual_steering.game import app as app_module
from virtual_steering.game import screens, storage
from virtual_steering.gamepad import output
from virtual_steering.gamepad.output import GamepadOutput, GamepadUnavailable, map_controls
from virtual_steering.gamepad.preview import BAR_HEIGHT, WIDTH, compose
from virtual_steering.steering.calibration import Calibration
from virtual_steering.steering.controls import Controls
from virtual_steering.tracking.pipeline import Stats
from virtual_steering.tracking.framing import NO_HANDS, Framing


def test_mapping_steering_drive_and_brake():
    assert map_controls(Controls(steer=0.5, throttle=1.0, hands_lost=False)) == (0.5, 0.0, 1.0)
    assert map_controls(Controls(steer=-1.0, throttle=-1.0, hands_lost=False)) == (-1.0, 1.0, 0.0)
    assert map_controls(Controls(steer=0.0, throttle=0.0, hands_lost=False)) == (0.0, 0.0, 0.35)


def test_mapping_is_clamped_and_released_without_hands():
    assert map_controls(Controls(steer=3, throttle=5, hands_lost=False)) == (1.0, 0.0, 1.0)
    assert map_controls(Controls(steer=0.7, throttle=1.0, hands_lost=True)) == (0.0, 0.0, 0.0)


class FakePad:
    def __init__(self):
        self.calls = []

    def left_joystick_float(self, x_value_float, y_value_float):
        self.calls.append(("stick", x_value_float, y_value_float))

    def left_trigger_float(self, value_float):
        self.calls.append(("lt", value_float))

    def right_trigger_float(self, value_float):
        self.calls.append(("rt", value_float))

    def update(self):
        self.calls.append("update")

    def reset(self):
        self.calls.append("reset")


def test_output_sends_every_axis_then_updates():
    pad = FakePad()
    out = GamepadOutput(pad)
    pad.calls.clear()
    state = out.send(Controls(steer=0.25, throttle=-1.0, hands_lost=False))
    assert state == (0.25, 1.0, 0.0)
    assert pad.calls == [("stick", 0.25, 0.0), ("lt", 1.0), ("rt", 0.0), "update"]


def test_output_starts_released_and_close_unplugs():
    pad = FakePad()
    out = GamepadOutput(pad)
    assert ("stick", 0.0, 0.0) in pad.calls and ("rt", 0.0) in pad.calls
    out.close()
    assert pad.calls[-2:] == ["reset", "update"]
    out.close()                                  # closing twice is harmless
    assert pad.calls.count("reset") == 1


def test_missing_driver_or_library_gives_a_helpful_error(monkeypatch):
    monkeypatch.setattr(output.sys, "platform", "linux")
    with pytest.raises(GamepadUnavailable, match="Windows"):
        output.create_pad()

    monkeypatch.setattr(output.sys, "platform", "win32")
    import builtins
    real_import = builtins.__import__

    def no_vgamepad(name, *args, **kwargs):
        if name == "vgamepad":
            raise ImportError
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_vgamepad)
    with pytest.raises(GamepadUnavailable, match="pip install vgamepad"):
        output.create_pad()


def test_driver_error_mentions_vigembus(monkeypatch):
    import sys
    import types
    fake = types.ModuleType("vgamepad")

    def broken():
        raise RuntimeError("VIGEM_ERROR_BUS_NOT_FOUND")

    fake.VX360Gamepad = broken
    monkeypatch.setitem(sys.modules, "vgamepad", fake)
    monkeypatch.setattr(output.sys, "platform", "win32")
    with pytest.raises(GamepadUnavailable, match="ViGEmBus"):
        output.create_pad()


def test_preview_picture_has_the_expected_size_with_and_without_a_frame():
    import numpy as np
    frame = np.full((180, 240, 3), 128, np.uint8)
    assert compose(frame, (0.5, 0.2, 0.9), "DRIVE").shape == (180 + BAR_HEIGHT, WIDTH, 3)
    assert compose(None, (0, 0, 0), "NO HANDS").shape == (180 + BAR_HEIGHT, WIDTH, 3)


class FakeController:
    def __init__(self):
        self.error = None
        self.large_preview = False
        self.controls = Controls(steer=0.4, throttle=1.0, hands_lost=False, gesture="DRIVE")

    def get(self):
        return self.controls, None

    def get_framing(self):
        return Framing(NO_HANDS)

    def get_hands(self):
        return None

    def set_calibration(self, calibration):
        pass

    def stats(self):
        return Stats()

    def stop(self):
        self.stopped = True


class FakeWindow:
    def __init__(self):
        self.closed = False
        self.shown = []
        self.destroyed = False

    def show(self, preview, state, gesture):
        self.shown.append((state, gesture))

    def close(self):
        self.destroyed = True


@pytest.fixture
def rig(monkeypatch):
    rig = type("Rig", (), {})()
    rig.controller, rig.pad, rig.window = FakeController(), FakePad(), FakeWindow()
    monkeypatch.setattr(app_module, "start_hand_controller", lambda: rig.controller)
    monkeypatch.setattr(app_module, "create_gamepad", lambda: GamepadOutput(rig.pad))
    monkeypatch.setattr(app_module, "open_gamepad_preview", lambda: rig.window)
    storage.save_calibration(Calibration(0, 0.4))
    return rig


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def open_gamepad_mode():
    app = app_module.App()
    for _ in range(4):
        app.handle_event(key(pygame.K_DOWN))             # Control a PC game
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.CALIBRATE
    app.handle_event(key(pygame.K_RETURN))               # skip: use the saved calibration
    return app


def test_menu_option_starts_gamepad_mode_and_sends_controls(rig):
    app = open_gamepad_mode()
    assert app.state == app_module.GAMEPAD
    rig.pad.calls.clear()
    app.update(0.016)
    app.draw()
    assert app.gamepad_state == (0.4, 0.0, 1.0)
    assert ("stick", 0.4, 0.0) in rig.pad.calls and ("rt", 1.0) in rig.pad.calls
    assert rig.window.shown[-1] == ((0.4, 0.0, 1.0), "DRIVE")
    pygame.quit()


def test_escape_stops_gamepad_mode_and_unplugs(rig):
    app = open_gamepad_mode()
    app.handle_event(key(pygame.K_ESCAPE))
    assert app.state == app_module.MENU
    assert rig.window.destroyed and rig.pad.calls[-2:] == ["reset", "update"]
    assert app.gamepad is None and app.controller is None
    pygame.quit()


def test_closing_the_preview_window_leaves_gamepad_mode(rig):
    app = open_gamepad_mode()
    rig.window.closed = True
    app.update(0.016)
    assert app.state == app_module.MENU and rig.window.destroyed
    pygame.quit()


def test_missing_driver_returns_to_the_menu_with_a_message(rig, monkeypatch):
    def unavailable():
        raise GamepadUnavailable("ViGEmBus driver not found - install it")

    monkeypatch.setattr(app_module, "create_gamepad", unavailable)
    app = open_gamepad_mode()
    assert app.state == app_module.MENU
    assert "ViGEmBus" in app.menu.message
    app.draw()
    pygame.quit()


def test_camera_failure_in_gamepad_mode_returns_to_the_menu(rig):
    app = open_gamepad_mode()
    rig.controller.error = "Could not open webcam 0"
    app.update(0.016)
    assert app.state == app_module.MENU and "webcam" in app.menu.message
    assert rig.pad.calls[-2:] == ["reset", "update"]
    pygame.quit()


def test_gamepad_screen_draws_all_states():
    pygame.init()
    surface = pygame.display.set_mode((960, 720))
    from virtual_steering.game.theme import Fonts
    screen = screens.GamepadScreen(Fonts(), screens.Backdrop())
    for state in ((0, 0, 0), (-1, 1, 0), (0.6, 0, 1)):
        screen.update(0.016)
        screen.draw(surface, state)
    pygame.quit()
