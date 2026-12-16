import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402

from game import settings as s  # noqa: E402
from game.game import Game  # noqa: E402
from game.hud import Hud, draw_wheel  # noqa: E402
from game.theme import Fonts  # noqa: E402


def make_surface():
    pygame.init()
    return pygame.Surface((s.WIDTH, s.HEIGHT))


def test_hud_draws_for_every_gesture():
    surface = make_surface()
    hud = Hud(Fonts())
    game = Game()
    for gesture in ("DRIVE", "BRAKE", "HOLD", "NO HANDS", "KEYS"):
        for steer in (-1.0, 0.0, 0.6):
            game.steer = steer
            hud.draw(surface, game, steer * 40, gesture, webcam_mode=True)
            hud.draw(surface, game, steer * 40, gesture, webcam_mode=False)


def test_wheel_turns_toward_the_target_angle():
    hud = Hud(Fonts())
    surface = make_surface()
    game = Game()
    for _ in range(30):
        hud.draw(surface, game, 60, "DRIVE", True)
    assert 55 < hud.wheel_angle <= 60
    for _ in range(30):
        hud.draw(surface, game, -60, "DRIVE", True)
    assert -60 <= hud.wheel_angle < -55


def test_wheel_angle_is_limited():
    hud = Hud(Fonts())
    surface = make_surface()
    for _ in range(60):
        hud.draw(surface, Game(), 500, "DRIVE", True)
    assert hud.wheel_angle <= 120


def test_wheel_is_drawn_at_its_center_and_rotates():
    surface = make_surface()
    surface.fill((0, 0, 0))
    draw_wheel(surface, (100, 100), 40, 0)
    straight = pygame.image.tostring(surface, "RGB")
    assert surface.get_at((100, 100))[:3] != (0, 0, 0)
    surface.fill((0, 0, 0))
    draw_wheel(surface, (100, 100), 40, 45)
    assert pygame.image.tostring(surface, "RGB") != straight
