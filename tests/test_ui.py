import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from virtual_steering.game import app as app_module  # noqa: E402
from virtual_steering.game import screens  # noqa: E402
from virtual_steering.game.theme import Fonts  # noqa: E402
from virtual_steering.game.ui import Menu  # noqa: E402


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def click(pos, kind):
    return pygame.event.Event(kind, pos=pos, button=1)


def make_menu():
    pygame.init()
    return Menu([("A", "a"), ("B", "b"), ("C", "c")], center_x=400, top=100)


def test_menu_keyboard_navigation_wraps():
    menu = make_menu()
    assert menu.index == 0
    menu.handle_event(key(pygame.K_DOWN))
    assert menu.index == 1
    menu.handle_event(key(pygame.K_UP))
    menu.handle_event(key(pygame.K_UP))
    assert menu.index == 2


def test_menu_enter_selects_current():
    menu = make_menu()
    menu.handle_event(key(pygame.K_DOWN))
    assert menu.handle_event(key(pygame.K_RETURN)) == "b"


def test_menu_mouse_hover_and_click():
    menu = make_menu()
    target = menu.buttons[2].rect.center
    menu.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=target, rel=(0, 0), buttons=(0,)))
    assert menu.index == 2
    assert menu.handle_event(click(target, pygame.MOUSEBUTTONDOWN)) is None
    assert menu.handle_event(click(target, pygame.MOUSEBUTTONUP)) == "c"


def test_click_released_elsewhere_does_nothing():
    menu = make_menu()
    inside = menu.buttons[0].rect.center
    menu.handle_event(click(inside, pygame.MOUSEBUTTONDOWN))
    assert menu.handle_event(click((5, 5), pygame.MOUSEBUTTONUP)) is None


def test_menu_screen_actions_and_escape():
    pygame.init()
    screen = screens.MenuScreen(Fonts(), screens.Backdrop())
    assert screen.handle_event(key(pygame.K_RETURN)) == screens.START
    assert screen.handle_event(key(pygame.K_ESCAPE)) == screens.QUIT
    labels = [b.label for b in screen.menu.buttons]
    assert labels == ["Start", "Difficulty", "How to play", "Recalibrate", "Control a PC game",
                      "Settings",
                      "Keyboard mode", "Quit"]


def test_screens_draw_without_errors():
    pygame.init()
    surface = pygame.display.set_mode((960, 720))
    fonts, backdrop = Fonts(), screens.Backdrop()
    for screen in (screens.MenuScreen(fonts, backdrop), screens.HowToScreen(fonts, backdrop)):
        for _ in range(5):
            screen.update(0.016)
            screen.draw(surface)


def test_howto_back():
    pygame.init()
    screen = screens.HowToScreen(Fonts(), screens.Backdrop())
    assert screen.handle_event(key(pygame.K_ESCAPE)) == screens.BACK
    assert screen.handle_event(click(screen.back.rect.center, pygame.MOUSEBUTTONUP)) == \
        screens.BACK


def test_app_flow_between_screens():
    app = app_module.App()
    assert app.state == app_module.MENU
    for _ in range(2):
        app.handle_event(key(pygame.K_DOWN))      # How to play
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.HOWTO
    app.handle_event(key(pygame.K_ESCAPE))
    assert app.state == app_module.MENU
    for _ in range(4):
        app.handle_event(key(pygame.K_DOWN))      # Keyboard mode (menu remembers its place)
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.COUNTDOWN
    assert app.controller is None
    app.update(0.016)
    app.draw()
    app.handle_event(key(pygame.K_ESCAPE))
    assert app.state == app_module.PAUSED
    app.handle_event(key(pygame.K_DOWN))
    app.handle_event(key(pygame.K_DOWN))           # Back to menu
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == app_module.MENU
    pygame.quit()


def test_menu_quit_stops_the_app():
    app = app_module.App()
    for _ in range(7):
        app.handle_event(key(pygame.K_DOWN))
    app.handle_event(key(pygame.K_RETURN))
    assert app.running is False
    pygame.quit()


def test_keyboard_flag_skips_the_menu():
    app = app_module.App(keyboard=True)
    assert app.state == app_module.COUNTDOWN
    pygame.quit()


def test_screen_changes_fade_in():
    app = app_module.App()
    app.update(1.0)
    assert app.fade == 0
    app.handle_event(key(pygame.K_DOWN))
    app.handle_event(key(pygame.K_DOWN))
    app.handle_event(key(pygame.K_RETURN))           # How to play
    assert app.fade == 1.0
    app.update(0.05)
    assert 0 < app.fade < 1.0
    app.draw()
    app.update(1.0)
    assert app.fade == 0
    pygame.quit()
