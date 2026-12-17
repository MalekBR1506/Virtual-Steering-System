import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from virtual_steering.game import settings as s  # noqa: E402
from virtual_steering.game.preview import draw_preview  # noqa: E402


def test_draw_preview_handles_none_and_frames():
    pygame.init()
    surface = pygame.Surface((s.WIDTH, s.HEIGHT))
    draw_preview(surface, None)
    frame = np.full((180, 240, 3), 200, dtype=np.uint8)
    draw_preview(surface, frame)
    assert surface.get_at((s.WIDTH - 100, 100))[:3] == (200, 200, 200)
