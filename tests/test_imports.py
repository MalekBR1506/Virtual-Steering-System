def test_packages_import():
    from virtual_steering import game, gamepad, steering, tracking

    assert game and gamepad and steering and tracking
