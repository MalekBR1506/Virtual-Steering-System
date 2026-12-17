import random

import pygame

from virtual_steering.game import settings as s
from virtual_steering.game.game import Game
from virtual_steering.game.road3d import SEG_LEN, Road3D, build_track, draw_car_rear, mix


def test_track_loops_back_to_ground_level():
    track = build_track()
    assert track[0].y1 == 0
    assert abs(track[-1].y2) < 1.0
    # every segment starts where the previous one ended
    for a, b in zip(track, track[1:]):
        assert a.y2 == b.y1


def test_track_has_curves_hills_and_roadside_objects():
    track = build_track()
    assert any(seg.curve > 1 for seg in track) and any(seg.curve < -1 for seg in track)
    assert max(seg.y2 for seg in track) > 1000
    kinds = {kind for seg in track for kind, _, _ in seg.sprites}
    assert {"tree", "pine", "pole", "sign", "board"} <= kinds


def test_track_is_the_same_every_time():
    a, b = build_track(), build_track()
    assert [x.curve for x in a] == [x.curve for x in b]
    assert [x.sprites for x in a] == [x.sprites for x in b]


def test_mix_blends_colors():
    assert mix((0, 0, 0), (100, 200, 50), 0.5) == (50, 100, 25)
    assert mix((9, 9, 9), (1, 1, 1), 0) == (9, 9, 9)


def test_road_draws_everywhere_on_the_play_area():
    game = Game(random.Random(1))
    surface = pygame.Surface((s.WIDTH, s.HEIGHT))
    surface.fill((255, 0, 255))
    game.draw(surface, pygame.font.Font(None, 24), pygame.font.Font(None, 40))
    # no magenta left in the play area; the HUD bar below is not touched
    for x, y in ((5, 5), (480, 300), (900, 590), (5, 590), (480, 255)):
        assert surface.get_at((x, y))[:3] != (255, 0, 255)
    assert surface.get_at((480, s.PLAY_HEIGHT + 10))[:3] == (255, 0, 255)


def test_drawing_works_all_along_the_lap_and_in_every_lane():
    game = Game(random.Random(2))
    road = game.road
    surface = pygame.Surface((s.WIDTH, s.HEIGHT))
    lap_pixels = road.length / 8.0
    for step in range(0, 40):
        game.dist = lap_pixels * step / 40
        game.player.x = s.ROAD_LEFT + 30 + (step % 5) * 85
        game.update(0.0)
        for v in game.traffic:
            v.y = game.screen_y(v)
        road.draw(surface, game)


def test_traffic_in_view_is_drawn_smaller_when_further_away():
    surface = pygame.Surface((300, 300))
    surface.fill((0, 0, 0))
    draw_car_rear(surface, 150, 200, 80, (200, 30, 30))
    near = sum(1 for x in range(300) for y in range(300) if surface.get_at((x, y))[:3] != (0, 0, 0))
    surface.fill((0, 0, 0))
    draw_car_rear(surface, 150, 200, 20, (200, 30, 30))
    far = sum(1 for x in range(300) for y in range(300) if surface.get_at((x, y))[:3] != (0, 0, 0))
    assert far < near / 8


def test_segment_length_matches_distance_units():
    assert SEG_LEN > 0 and Road3D().length == len(Road3D().segments) * SEG_LEN
