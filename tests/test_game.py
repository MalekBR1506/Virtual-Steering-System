import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from game import settings as s  # noqa: E402
from game.entities import Car, collides, lane_center  # noqa: E402
from game.game import GAME_OVER, PLAYING, Game  # noqa: E402


def make_game():
    return Game(random.Random(1))


def test_cars_overlapping_collide():
    a = Car(300, 300, (0, 0, 0))
    b = Car(310, 320, (0, 0, 0))
    assert collides(a, b)


def test_cars_in_different_lanes_do_not_collide():
    a = Car(lane_center(0), 300, (0, 0, 0))
    b = Car(lane_center(1), 300, (0, 0, 0))
    assert not collides(a, b)


def test_accelerate_increases_speed():
    g = make_game()
    before = g.speed
    g.update(0.1, throttle=1)
    assert g.speed > before


def test_brake_decreases_speed():
    g = make_game()
    before = g.speed
    g.update(0.1, throttle=-1)
    assert g.speed < before


def test_speed_is_capped():
    g = make_game()
    for _ in range(1000):
        g.obstacles.clear()
        g.update(0.05, throttle=1)
    assert g.speed == s.MAX_SPEED


def test_hands_lost_slows_car_down():
    g = make_game()
    before = g.speed
    g.update(0.1, throttle=1, hands_lost=True)
    assert g.speed < before


def test_steering_moves_car_and_stays_on_road():
    g = make_game()
    x = g.player.x
    g.update(0.1, steer=1)
    assert g.player.x > x
    for _ in range(200):
        g.obstacles.clear()
        g.update(0.05, steer=1)
    assert g.player.x < s.ROAD_RIGHT


def test_score_grows_while_driving():
    g = make_game()
    g.update(0.5)
    assert g.score > 0


def test_obstacles_spawn():
    g = make_game()
    for _ in range(100):
        g.obstacles.clear() if g.state == GAME_OVER else None
        g.update(0.05)
    assert g.obstacles or g.state == GAME_OVER


def test_collision_ends_game_and_reset_restarts():
    g = make_game()
    g.obstacles.append(Car(g.player.x, g.player.y, (0, 0, 0)))
    g.update(0.01)
    assert g.state == GAME_OVER
    g.reset()
    assert g.state == PLAYING
    assert g.score == 0
    assert g.obstacles == []


def test_game_over_freezes_the_game():
    g = make_game()
    g.state = GAME_OVER
    score = g.score
    g.update(1.0, throttle=1)
    assert g.score == score
