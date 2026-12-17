from virtual_steering.tracking.hand_tracker import assign_sides


def hand(wrist_x):
    return [(wrist_x, 0.5)] * 21


def test_no_hands():
    hands = assign_sides([])
    assert not hands.any and not hands.both


def test_two_hands_ordered_by_x():
    hands = assign_sides([hand(0.8), hand(0.2)])
    assert hands.both
    assert hands.left[0][0] == 0.2
    assert hands.right[0][0] == 0.8


def test_single_hand_side_from_position():
    assert assign_sides([hand(0.2)]).left is not None
    assert assign_sides([hand(0.7)]).right is not None
    assert assign_sides([hand(0.7)]).left is None


def test_frames_are_shrunk_for_inference_but_small_ones_are_left_alone():
    import numpy as np

    from virtual_steering.tracking.hand_tracker import shrink

    assert shrink(np.zeros((720, 1280, 3), np.uint8)).shape == (360, 640, 3)
    assert shrink(np.zeros((1080, 1920, 3), np.uint8)).shape == (360, 640, 3)
    small = np.zeros((480, 640, 3), np.uint8)
    assert shrink(small) is small
