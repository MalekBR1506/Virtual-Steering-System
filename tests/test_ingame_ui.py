import json
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from virtual_steering.game import app as app_module  # noqa: E402
from virtual_steering.game import storage  # noqa: E402
from virtual_steering.game.entities import Vehicle  # noqa: E402


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1)


def playing_app():
    app = app_module.App(keyboard=True)
    for _ in range(300):
        app.update(0.02)
    assert app.state == app_module.PLAY
    return app


def crash(app):
    """Put a car right on top of the player."""
    g = app.game
    v = Vehicle(0, g.dist, 0, (0, 0, 0))  # same road position as the player
    v.x = g.player.x
    g.traffic.append(v)
    g.speed = 100
    app.update(0.02)


# --- storage ------------------------------------------------------------------

def test_best_score_round_trip(tmp_path):
    path = tmp_path / "s" / "save.json"
    assert storage.load_best(path) == 0
    storage.save_best(321, path)
    assert storage.load_best(path) == 321


def test_corrupt_save_file_is_ignored(tmp_path):
    path = tmp_path / "save.json"
    path.write_text("not json")
    assert storage.load_best(path) == 0
    path.write_text(json.dumps({"best": "abc"}))
    assert storage.load_best(path) == 0
    path.write_text(json.dumps([1, 2]))
    assert storage.load_best(path) == 0


def test_save_to_unwritable_place_does_not_raise(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    storage.save_best(5, blocker / "save.json")


# --- pause and buttons --------------------------------------------------------

def test_pause_freezes_and_resume_continues():
    app = playing_app()
    app.handle_event(key(pygame.K_p))
    assert app.state == app_module.PAUSED
    dist = app.game.dist
    for _ in range(20):
        app.update(0.02)
    assert app.game.dist == dist
    app.draw()
    app.handle_event(key(pygame.K_p))
    assert app.state == app_module.PLAY
    pygame.quit()


def test_pause_button_is_clickable():
    app = playing_app()
    pause = next(b for b in app.hud_buttons if b.action == app_module.PAUSE)
    app.handle_event(click(pause.rect.center))
    assert app.state == app_module.PAUSED
    pygame.quit()


def test_restart_button_restarts_with_countdown():
    app = playing_app()
    restart = next(b for b in app.hud_buttons if b.action == app_module.RESTART)
    app.handle_event(click(restart.rect.center))
    assert app.state == app_module.COUNTDOWN
    assert app.game.speed == 0
    pygame.quit()


def test_pause_menu_restart_and_menu():
    app = playing_app()
    app.handle_event(key(pygame.K_ESCAPE))
    app.handle_event(key(pygame.K_DOWN))            # Restart
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.COUNTDOWN
    pygame.quit()


# --- game over ----------------------------------------------------------------

def test_crash_shows_game_over_and_saves_best():
    app = playing_app()
    app.game.score = 120
    crash(app)
    assert app.state == app_module.OVER
    assert app.game.new_best
    assert storage.load_best() == 120
    app.draw()
    pygame.quit()


def test_lower_score_does_not_overwrite_best():
    storage.save_best(500)
    app = app_module.App(keyboard=True)
    assert app.game.best == 500
    for _ in range(300):
        app.update(0.02)
    app.game.score = 10
    crash(app)
    assert not app.game.new_best
    assert storage.load_best() == 500
    pygame.quit()


def test_game_over_restart_and_back_to_menu():
    app = playing_app()
    crash(app)
    app.handle_event(key(pygame.K_RETURN))           # Restart is selected first
    assert app.state == app_module.COUNTDOWN
    for _ in range(300):
        app.update(0.02)
    crash(app)
    app.handle_event(key(pygame.K_DOWN))
    app.handle_event(key(pygame.K_RETURN))           # Back to menu
    assert app.state == app_module.MENU
    pygame.quit()


def test_r_restarts_after_game_over():
    app = playing_app()
    crash(app)
    app.handle_event(key(pygame.K_r))
    assert app.state == app_module.COUNTDOWN
    pygame.quit()
