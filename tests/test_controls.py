from steering.controls import ControlMapper
from tracking.hand_tracker import Hands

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


def test_starts_in_lost_state():
    assert mapper().update(Hands()).hands_lost


def test_open_hands_accelerate():
    m = mapper()
    for _ in range(5):
        c = m.update(hands())
    assert not c.hands_lost
    assert c.throttle == 1.0
    assert c.steer == 0


def test_fists_brake():
    m = mapper()
    for _ in range(5):
        c = m.update(hands(extended=False))
    assert c.throttle == -1.0


def test_tilt_steers_right():
    m = mapper()
    for _ in range(5):
        c = m.update(hands(ly=0.3, ry=0.7))
    assert c.steer > 0
    assert c.angle > 0


def test_short_dropout_is_not_lost():
    m = mapper()
    for _ in range(5):
        m.update(hands())
    assert not m.update(Hands()).hands_lost


def test_long_dropout_is_lost_and_resets():
    m = mapper()
    for _ in range(5):
        m.update(hands(ly=0.3, ry=0.7))
    for _ in range(3):
        c = m.update(Hands())
    assert c.hands_lost
    assert c.steer == 0 and c.throttle == 0


def test_single_hand_counts_as_lost():
    m = mapper()
    for _ in range(5):
        c = m.update(Hands(left=make_hand(0.2, 0.5)))
    assert c.hands_lost


def test_gesture_label_follows_hands():
    m = mapper()
    for _ in range(5):
        c = m.update(hands())
    assert c.gesture == "OPEN"
    for _ in range(5):
        c = m.update(hands(extended=False))
    assert c.gesture == "FIST"


def test_gesture_is_none_when_lost():
    assert mapper().update(Hands()).gesture == "NONE"
