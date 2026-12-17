import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402

from virtual_steering.game import settings as s  # noqa: E402
from virtual_steering.game.game import Game  # noqa: E402
from virtual_steering.game.hud import THROTTLE_BAR, Hud, draw_wheel, throttle_levels  # noqa: E402
from virtual_steering.game.theme import Fonts  # noqa: E402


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


def test_throttle_bar_follows_the_pedal_and_marks_hold_speed():
    game = Game()
    game.speed = game.max_speed * 0.5
    game.pedal, game.throttle = 0.8, 0.6
    pedal, hold, braking = throttle_levels(game)
    assert pedal == 0.8 and 0 < hold < pedal and not braking
    game.throttle = -1.0
    assert throttle_levels(game)[2] is True


def test_hold_marker_rises_with_speed():
    game = Game()
    game.speed = game.max_speed * 0.2
    low = throttle_levels(game)[1]
    game.speed = game.max_speed * 0.9
    assert throttle_levels(game)[1] > low


def test_throttle_bar_is_drawn_inside_the_hud_bar():
    surface = make_surface()
    hud = Hud(Fonts())
    game = Game()
    game.speed, game.pedal = game.max_speed * 0.5, 1.0
    hud.draw(surface, game, 0, "DRIVE", True)
    assert surface.get_at((THROTTLE_BAR.centerx, THROTTLE_BAR.bottom - 4))[:3] != (14, 16, 24)
    assert THROTTLE_BAR.bottom <= s.HEIGHT


def test_text_and_wheel_pictures_are_reused_between_frames():
    from virtual_steering.game import hud, theme
    fonts = Fonts()
    assert theme.render_text(fonts.small, "SCORE", theme.TEXT) is \
        theme.render_text(fonts.small, "SCORE", theme.TEXT)
    assert theme.render_text(fonts.small, "SCORE", theme.TEXT) is not \
        theme.render_text(fonts.small, "SCORE", theme.BAD)
    surface = make_surface()
    hud.draw_wheel(surface, (100, 100), 46, 10.2)
    hud.draw_wheel(surface, (100, 100), 46, 9.8)             # the same whole degree
    assert (46, 10) in hud._wheels and len(hud._wheels) >= 1


def test_the_caches_start_over_when_full():
    from virtual_steering.game import theme
    fonts = Fonts()
    for i in range(theme.CACHE_LIMIT + 5):
        theme.render_text(fonts.small, f"text {i}", theme.TEXT)
    assert len(theme._texts) <= theme.CACHE_LIMIT
