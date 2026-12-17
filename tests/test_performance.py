import pygame

from virtual_steering.game import app as app_module
from virtual_steering.game import performance as levels
from virtual_steering.game import settings_screen, storage
from virtual_steering.game.app import start_hand_controller as real_start_hand_controller
from virtual_steering.game.road3d import DRAW_SEGMENTS, Road3D
from virtual_steering.tracking.cameras import CameraInfo


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code, unicode="")


def test_levels_do_less_work_from_high_to_low():
    high, balanced, low = levels.LEVELS
    assert high.road_segments > balanced.road_segments > low.road_segments
    assert high.infer_width > balanced.infer_width > low.infer_width
    assert low.camera == (640, 480) and high.camera == (1280, 720)
    assert high.scenery and not low.scenery


def test_lookup_and_the_recommended_level_for_this_pc():
    assert levels.by_name("low") is levels.LOW
    assert levels.by_name("") is levels.recommended()
    assert levels.recommended(12) is levels.HIGH
    assert levels.recommended(6) is levels.BALANCED
    assert levels.recommended(2) is levels.LOW


def test_the_saved_level_is_remembered():
    assert storage.load_performance() == ""
    storage.save_performance("Low")
    assert storage.load_performance() == "Low"


def test_a_lower_level_draws_a_shorter_road_without_scenery():
    pygame.init()
    surface = pygame.Surface((960, 720))
    road = Road3D()
    assert road.draw_segments == DRAW_SEGMENTS and road.scenery
    road.set_detail(levels.LOW.road_segments, levels.LOW.scenery)
    assert road.draw_segments == levels.LOW.road_segments and not road.scenery
    road.set_detail(9999, True)
    assert road.draw_segments == DRAW_SEGMENTS                    # never more than the track has
    from virtual_steering.game.game import Game
    game = Game()
    game.road.set_detail(50, False)
    game.road.draw(surface, game)


def test_the_setting_applies_saves_and_restarts_the_camera(monkeypatch):
    app = app_module.App()
    app.scanner.wait()
    app.state = app_module.SETTINGS
    screen = app.settings_screen
    screen.set_cameras([CameraInfo(0, "Integrated Webcam")])
    first = app.camera.controller
    screen.index = [r.label for r in screen.rows].index("Performance")
    start = [level.name for level in levels.LEVELS].index(screen.performance)
    for _ in range(2):
        app.handle_event(key(pygame.K_RIGHT))
    expected = levels.LEVELS[(start + 2) % 3]
    assert app.performance is expected and storage.load_performance() == expected.name
    assert app.game.road.draw_segments == expected.road_segments
    assert app.backdrop.road.draw_segments == expected.road_segments
    assert first.stopped and app.camera.controller is not first      # new level, new pipeline
    assert settings_screen.BACK == "back"
    pygame.quit()


def test_the_camera_is_started_with_the_levels_settings(monkeypatch):
    storage.save_performance("Low")
    created = {}

    class Controller:
        def __init__(self, index, resolution):
            created["resolution"] = resolution

        def start(self):
            pass

    import virtual_steering.tracking.controller as controller_module
    monkeypatch.setattr(controller_module, "HandController", Controller)
    controller = real_start_hand_controller()
    assert created["resolution"] == (640, 480) and controller.infer_width == 320
    storage.save_camera(0, "1280x720")
    real_start_hand_controller()
    assert created["resolution"] == (1280, 720)             # an explicit resolution wins
