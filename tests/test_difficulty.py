import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from virtual_steering.game import app as app_module  # noqa: E402
from virtual_steering.game import difficulty as modes  # noqa: E402
from virtual_steering.game import storage  # noqa: E402
from virtual_steering.game.game import Game  # noqa: E402


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code, unicode="")


def test_modes_get_harder_in_speed_and_traffic():
    easy, normal, hard = modes.MODES
    assert easy.max_speed < normal.max_speed < hard.max_speed
    assert easy.traffic < normal.traffic < hard.traffic


def test_lookup_ignores_case_and_falls_back_to_normal():
    assert modes.by_name("hard") is modes.HARD
    assert modes.by_name("nonsense") is modes.NORMAL
    assert modes.by_name(None) is modes.NORMAL


def test_next_mode_cycles():
    assert modes.next_mode(modes.EASY) is modes.NORMAL
    assert modes.next_mode(modes.HARD) is modes.EASY


def test_strength_starts_low_and_rises_smoothly_to_full():
    for mode in modes.MODES:
        values = [modes.strength(mode, t) for t in range(0, int(mode.ramp_seconds) + 30)]
        assert values[0] == mode.start
        assert all(b >= a for a, b in zip(values, values[1:]))
        assert values[-1] == 1.0


def test_level_runs_from_one_to_the_top():
    mode = modes.NORMAL
    assert modes.level(mode, 0) == 1
    assert modes.level(mode, mode.ramp_seconds * 10) == modes.LEVELS


def test_a_race_starts_below_full_speed_and_gets_there():
    game = Game(random.Random(1), difficulty=modes.HARD)
    assert game.max_speed < modes.HARD.max_speed
    assert game.traffic_target < modes.HARD.traffic
    game.state = "playing"
    game.elapsed = modes.HARD.ramp_seconds
    assert game.max_speed == modes.HARD.max_speed
    assert game.traffic_target == modes.HARD.traffic
    assert game.level == modes.LEVELS


def test_traffic_target_differs_per_mode():
    targets = [Game(random.Random(1), difficulty=m).traffic_target for m in modes.MODES]
    assert targets == sorted(targets) and len(set(targets)) == 3


def test_difficulty_is_saved_and_defaults_to_normal():
    assert storage.load_difficulty() == "Normal"
    storage.save_difficulty("Hard")
    assert storage.load_difficulty() == "Hard"


def test_menu_cycles_with_left_right_and_saves():
    app = app_module.App()
    assert app.difficulty is modes.NORMAL
    app.menu.menu.index = 1
    app.handle_event(key(pygame.K_RIGHT))
    assert app.difficulty is modes.HARD
    assert "Hard" in app.menu.menu.buttons[1].label
    app.handle_event(key(pygame.K_RETURN))
    assert app.difficulty is modes.EASY
    app.handle_event(key(pygame.K_LEFT))
    assert app.difficulty is modes.HARD
    assert storage.load_difficulty() == "Hard"
    pygame.quit()


def test_saved_difficulty_is_restored_and_used_for_a_race():
    storage.save_difficulty("Easy")
    app = app_module.App()
    assert app.difficulty is modes.EASY
    assert "Easy" in app.menu.menu.buttons[1].label
    app.start_game(webcam=False)
    assert app.game.difficulty is modes.EASY
    pygame.quit()


def test_menu_button_shows_the_mode():
    app = app_module.App()
    assert app.menu.menu.buttons[1].label == "Difficulty: Normal"
    pygame.quit()
