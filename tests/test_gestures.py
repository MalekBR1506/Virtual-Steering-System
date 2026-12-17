from virtual_steering.steering.gestures import (
    BRAKE,
    DRIVE,
    FIST,
    NEUTRAL,
    OPEN,
    UNKNOWN,
    Debouncer,
    classify_hand,
    extended_fingers,
    throttle_from_hands,
)

TIPS = (8, 12, 16, 20)
PIPS = (6, 10, 14, 18)


def make_hand(extended):
    """Synthetic hand: wrist at origin, `extended` fingers pointing far away."""
    hand = [(0.0, 0.0)] * 21
    for i, (tip, pip) in enumerate(zip(TIPS, PIPS)):
        hand[pip] = (0.1 * (i + 1), 0.1)
        hand[tip] = (0.1 * (i + 1), 0.3 if i < extended else 0.05)
    return hand


OPEN_HAND = make_hand(4)
FIST_HAND = make_hand(0)


def test_open_hand_has_four_extended_fingers():
    assert extended_fingers(OPEN_HAND) == 4


def test_classify_open():
    assert classify_hand(make_hand(4)) == OPEN
    assert classify_hand(make_hand(3)) == OPEN


def test_classify_fist():
    assert classify_hand(make_hand(0)) == FIST
    assert classify_hand(make_hand(1)) == FIST


def test_classify_in_between_is_unknown():
    assert classify_hand(make_hand(2)) == UNKNOWN


def test_rotation_does_not_matter():
    hand = [(-y, x) for x, y in OPEN_HAND]  # rotated 90 degrees
    assert classify_hand(hand) == OPEN


def test_both_fists_drive():
    assert throttle_from_hands(FIST_HAND, FIST_HAND) == DRIVE


def test_both_open_brake():
    assert throttle_from_hands(OPEN_HAND, OPEN_HAND) == BRAKE


def test_one_open_hand_brakes():
    assert throttle_from_hands(OPEN_HAND, FIST_HAND) == BRAKE
    assert throttle_from_hands(FIST_HAND, OPEN_HAND) == BRAKE


def test_single_open_hand_brakes():
    assert throttle_from_hands(None, OPEN_HAND) == BRAKE
    assert throttle_from_hands(OPEN_HAND, None) == BRAKE


def test_single_fist_is_neutral():
    assert throttle_from_hands(FIST_HAND, None) == NEUTRAL


def test_no_hands_is_neutral():
    assert throttle_from_hands(None, None) == NEUTRAL


def test_in_between_pose_does_not_drive():
    assert throttle_from_hands(FIST_HAND, make_hand(2)) == NEUTRAL


def test_debouncer_ignores_single_frame_glitch():
    d = Debouncer(frames=3)
    assert d.update(DRIVE) == NEUTRAL
    assert d.update(DRIVE) == NEUTRAL
    assert d.update(DRIVE) == DRIVE
    assert d.update(BRAKE) == DRIVE
    assert d.update(DRIVE) == DRIVE


def test_debouncer_switches_after_enough_frames():
    d = Debouncer(frames=2, initial=DRIVE)
    d.update(BRAKE)
    assert d.update(BRAKE) == BRAKE


def test_debouncer_with_one_frame_is_immediate():
    d = Debouncer(frames=1)
    assert d.update(BRAKE) == BRAKE
