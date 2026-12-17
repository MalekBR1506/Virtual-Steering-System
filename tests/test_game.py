import os
import random

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from virtual_steering.game import settings as s  # noqa: E402
from virtual_steering.game.difficulty import Difficulty  # noqa: E402
from virtual_steering.game.entities import Car, Vehicle, collides, lane_center  # noqa: E402
from virtual_steering.game.game import GAME_OVER, PLAYING, Game  # noqa: E402


def make_game():
    return Game(random.Random(1), difficulty=Difficulty("Flat", s.MAX_SPEED, 9, 1.0, 1.0))


def empty_game():
    """A game with no traffic and no spawning, for isolated physics checks."""
    g = make_game()
    g.traffic.clear()
    g.spawn_timer = -1e9
    return g


def add_vehicle(g, lane, gap, speed):
    """Add a vehicle `gap` pixels ahead of the player's front position."""
    v = Vehicle(lane, g.dist + gap, speed, (0, 0, 0))
    v.y = g.screen_y(v)
    g.traffic.append(v)
    return v


# --- cars and collisions ------------------------------------------------------


def test_cars_overlapping_collide():
    assert collides(Car(300, 300, (0, 0, 0)), Car(310, 320, (0, 0, 0)))


def test_cars_in_different_lanes_do_not_collide():
    a = Car(lane_center(0), 300, (0, 0, 0))
    b = Car(lane_center(1), 300, (0, 0, 0))
    assert not collides(a, b)


# --- driving ------------------------------------------------------------------


def test_game_starts_standing_still():
    assert make_game().speed == 0


def test_drive_increases_speed_and_is_capped():
    g = empty_game()
    g.update(0.1, throttle=1)
    assert g.speed > 0
    for _ in range(500):
        g.update(0.05, throttle=1)
    assert g.speed == pytest.approx(s.MAX_SPEED, rel=0.001)


def test_brake_decreases_speed():
    g = empty_game()
    g.speed = 400
    g.update(0.1, throttle=-1)
    assert g.speed < 400


def test_hands_lost_slows_car_down():
    g = empty_game()
    g.speed = 400
    g.update(0.1, throttle=1, hands_lost=True)
    assert g.speed < 400


def test_steering_moves_car_and_stays_on_road():
    g = empty_game()
    g.speed = 300
    x = g.player.x
    g.update(0.1, steer=1)
    assert g.player.x > x
    for _ in range(200):
        g.update(0.05, steer=1)
    assert g.player.x < s.ROAD_RIGHT


def test_distance_and_score_grow_while_driving():
    g = empty_game()
    g.speed = 400
    g.update(0.5)
    assert g.distance_m > 0
    assert g.score > 0


# --- traffic physics ----------------------------------------------------------


def test_traffic_keeps_moving_while_player_is_stopped():
    g = empty_game()
    v = add_vehicle(g, 0, 300, 300)
    y = v.y
    g.update(0.5)  # player speed is 0
    assert v.y < y  # it drove away, up the screen


def test_braking_lets_traffic_pull_away():
    g = empty_game()
    g.speed = 400
    v = add_vehicle(g, 0, 400, 300)
    gap_before = v.dist - g.dist
    for _ in range(20):
        g.update(0.05, throttle=-1)
    assert v.dist - g.dist > gap_before


def test_going_faster_catches_up_with_traffic():
    g = empty_game()
    g.speed = 800
    v = add_vehicle(g, 0, 600, 300)
    gap_before = v.dist - g.dist
    for _ in range(10):
        g.update(0.05, throttle=1)
    assert v.dist - g.dist < gap_before
    assert v.y > g.screen_y(Vehicle(0, g.dist + gap_before, 0, (0, 0, 0)))


def test_traffic_speed_is_independent_of_player():
    g = empty_game()
    v = add_vehicle(g, 0, 600, 250)
    g.speed = 700
    g.update(0.1, throttle=1)
    assert v.speed == 250


def test_screen_position_is_the_gap_to_the_player():
    g = empty_game()
    v = add_vehicle(g, 0, 300, 250)
    assert g.screen_y(v) == s.PLAYER_Y - 300


def test_no_collision_with_a_car_in_another_lane():
    g = empty_game()
    g.speed = 600
    player_lane = min(range(s.LANES), key=lambda n: abs(lane_center(n) - g.player.x))
    other = (player_lane + 1) % s.LANES
    add_vehicle(g, other, 150, 200)
    for _ in range(60):
        g.update(0.02, throttle=1)
    assert g.state == PLAYING


def test_hitting_a_car_ends_the_game():
    g = empty_game()
    g.speed = 600
    player_lane = min(range(s.LANES), key=lambda n: abs(lane_center(n) - g.player.x))
    add_vehicle(g, player_lane, 120, 150)
    for _ in range(60):
        g.update(0.02)
    assert g.state == GAME_OVER


def test_overtaking_gives_a_bonus_once():
    g = empty_game()
    g.speed = 600
    other = (min(range(s.LANES), key=lambda n: abs(lane_center(n) - g.player.x)) + 1) % s.LANES
    v = add_vehicle(g, other, 100, 150)
    g.score = 0
    for _ in range(60):
        g.update(0.02, throttle=1)
    assert v.passed
    bonus_score = g.score
    g.update(0.02)
    assert g.score - bonus_score < s.OVERTAKE_BONUS


def test_slow_cars_never_overlap_in_a_lane():
    g = empty_game()
    add_vehicle(g, 0, 800, 150)
    add_vehicle(g, 0, 700, 400)  # faster car behind a slow one
    for _ in range(100):
        g.update(0.05)
    a, b = sorted(g.traffic, key=lambda v: v.dist)
    assert b.dist - a.dist >= s.LANE_GAP - 1e-6


def test_traffic_spawns_and_leaves_a_free_lane():
    g = make_game()
    for _ in range(400):
        g.update(0.05, throttle=1)
        if g.state == GAME_OVER:
            g.reset()
        for dist in {round(v.dist, -2) for v in g.traffic}:
            lanes = {v.lane for v in g.traffic if abs(v.dist - dist) < s.LANE_GAP}
            assert len(lanes) < s.LANES
    assert g.traffic


def test_reset_restarts():
    g = make_game()
    g.state = GAME_OVER
    g.score = 50
    g.reset()
    assert g.state == PLAYING
    assert g.score == 0
    assert g.speed == 0


def test_game_over_freezes_the_game():
    g = make_game()
    g.state = GAME_OVER
    score = g.score
    g.update(1.0, throttle=1)
    assert g.score == score
