def test_packages_import():
    import game
    import steering
    import tracking

    assert game and steering and tracking
