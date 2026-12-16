from tracking.hand_tracker import assign_sides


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
