import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from virtual_steering.game import app as app_module  # noqa: E402
from virtual_steering.game.countdown import GO_SECONDS, STEP_SECONDS, Countdown  # noqa: E402
from virtual_steering.game.sound import Sounds  # noqa: E402
from virtual_steering.game.theme import Fonts  # noqa: E402


def run(countdown, seconds, step=0.05):
    events = []
    for _ in range(int(round(seconds / step))):
        begun = countdown.update(step)
        if begun:
            events.append(begun)
    return events


def test_counts_three_two_one_go():
    c = Countdown()
    events = run(c, 3 * STEP_SECONDS + GO_SECONDS + 0.5)
    assert events == ["3", "2", "1", "GO!"]
    assert c.finished


def test_not_finished_before_go_is_over():
    c = Countdown()
    run(c, 3 * STEP_SECONDS + 0.2)
    assert c.label == "GO!"
    assert not c.finished


def test_labels_in_order():
    c = Countdown()
    assert c.label == "3"
    run(c, STEP_SECONDS + 0.05)
    assert c.label == "2"


def test_reset_restarts():
    c = Countdown()
    run(c, 10)
    c.reset()
    assert not c.finished
    assert c.label == "3"


def test_countdown_draws_every_step():
    pygame.init()
    surface = pygame.display.set_mode((960, 720))
    fonts = Fonts()
    c = Countdown()
    for _ in range(100):
        c.update(0.04)
        c.draw(surface, fonts, "hint")


def test_sounds_are_created_or_silently_disabled():
    pygame.init()
    sounds = Sounds()
    sounds.play("tick")
    sounds.play("go")
    sounds.play("unknown")


def test_car_cannot_move_before_go(monkeypatch):
    app = app_module.App(keyboard=True)
    monkeypatch.setattr(app_module, "keyboard_controls", lambda keys: (0.0, True, False, False))
    assert app.state == app_module.COUNTDOWN
    for _ in range(int((3 * STEP_SECONDS) / 0.02)):
        app.update(0.02)
    assert app.state == app_module.COUNTDOWN
    assert app.game.speed == 0
    assert app.game.dist == 0
    for _ in range(int((GO_SECONDS + 0.3) / 0.02)):
        app.update(0.02)
    assert app.state == app_module.PLAY
    app.update(0.5)
    assert app.game.speed > 0
    pygame.quit()


def test_restart_runs_the_countdown_again():
    app = app_module.App(keyboard=True)
    for _ in range(300):
        app.update(0.02)
    assert app.state == app_module.PLAY
    app.game.state = "game_over"
    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    assert app.state == app_module.COUNTDOWN
    assert app.game.speed == 0
    pygame.quit()
