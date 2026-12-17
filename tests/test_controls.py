from virtual_steering.steering.controls import ControlMapper
from virtual_steering.tracking.hand_tracker import Hands

TIPS = (8, 12, 16, 20)
PIPS = (6, 10, 14, 18)


def make_hand(cx, cy, extended=True):
    """Synthetic hand centred on (cx, cy) with open or closed fingers."""
    hand = [(cx, cy)] * 21
    for tip, pip in zip(TIPS, PIPS):
        hand[pip] = (cx, cy - 0.05)
        hand[tip] = (cx, cy - 0.15) if extended else (cx, cy - 0.01)
    return hand


def hands(ly=0.5, ry=0.5, extended=True):
    return Hands(left=make_hand(0.2, ly, extended), right=make_hand(0.8, ry, extended))


def mapper():
    return ControlMapper(lost_after=3)


def settle(m, h, n=5):
    for _ in range(n):
        c = m.update(h)
    return c


def test_starts_in_lost_state():
    c = mapper().update(Hands())
    assert c.hands_lost
    assert c.gesture == "NO HANDS"


def test_both_fists_at_the_neutral_height_hold_the_speed():
    c = settle(mapper(), hands(extended=False))
    assert not c.hands_lost
    assert c.throttle == 0.0
    assert c.gesture == "DRIVE"
    assert c.steer == 0


def test_open_hands_brake():
    c = settle(mapper(), hands(extended=True))
    assert c.throttle == -1.0
    assert c.gesture == "BRAKE"


def test_one_open_hand_brakes_while_driving():
    m = mapper()
    settle(m, hands(extended=False))
    mixed = Hands(left=make_hand(0.2, 0.5, False), right=make_hand(0.8, 0.5, True))
    c = settle(m, mixed)
    assert c.throttle == -1.0
    assert not c.hands_lost


def test_single_open_hand_brakes_without_steering():
    c = settle(mapper(), Hands(right=make_hand(0.8, 0.5, True)))
    assert c.throttle == -1.0
    assert c.steer == 0
    assert not c.hands_lost


def test_tilt_steers_right_while_driving():
    c = settle(mapper(), hands(ly=0.3, ry=0.7, extended=False))
    assert c.steer > 0
    assert c.angle > 0
    assert c.throttle == 0.0               # the hands' average height is still neutral


def test_tilt_steers_left():
    c = settle(mapper(), hands(ly=0.7, ry=0.3, extended=False))
    assert c.steer < 0


def test_short_dropout_is_not_lost():
    m = mapper()
    settle(m, hands(extended=False))
    assert not m.update(Hands()).hands_lost


def test_long_dropout_is_lost_and_resets():
    m = mapper()
    settle(m, hands(ly=0.3, ry=0.7, extended=False))
    c = settle(m, Hands(), 3)
    assert c.hands_lost
    assert c.steer == 0 and c.throttle == 0
    assert c.gesture == "NO HANDS"


def test_single_fist_counts_as_lost():
    c = settle(mapper(), Hands(left=make_hand(0.2, 0.5, False)))
    assert c.hands_lost
