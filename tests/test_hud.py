import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402

from game import settings as s  # noqa: E402
from game.hud import draw_controls_hud  # noqa: E402


def test_hud_draws_for_every_gesture():
    pygame.init()
    surface = pygame.Surface((s.WIDTH, s.HEIGHT))
    font = pygame.font.SysFont("arial", 20)
    for gesture in ("OPEN", "FIST", "NONE", "KEYS"):
        for steer in (-1.0, 0.0, 0.6):
            draw_controls_hud(surface, font, steer, steer * 45, gesture, 120)
