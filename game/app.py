"""The application: menu, how to play and the game, wired together."""
import pygame

from game import screens
from game import settings as s
from game.countdown import Countdown
from game.game import GAME_OVER, Game
from game.hud import Hud
from game.preview import draw_preview
from game.sound import Sounds
from game.theme import Fonts

MENU = "menu"
HOWTO = "howto"
COUNTDOWN = "countdown"
PLAY = "play"


def keyboard_controls(keys):
    steer = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
    throttle = float(keys[pygame.K_UP]) - float(keys[pygame.K_DOWN])
    return steer, throttle


def start_hand_controller():
    """Start webcam tracking in the background (the window opens right away)."""
    from tracking.controller import HandController
    controller = HandController()
    controller.start()
    return controller


class App:
    def __init__(self, keyboard=False):
        pygame.init()
        self.screen = pygame.display.set_mode((s.WIDTH, s.HEIGHT))
        pygame.display.set_caption("Virtual Steering System")
        self.clock = pygame.time.Clock()
        self.fonts = Fonts()
        self.hud = Hud(self.fonts)
        self.game = Game()
        self.countdown = Countdown()
        self.sounds = Sounds()
        self.controller = None
        self.notice = ""
        self.running = True
        self.preview, self.angle, self.gesture = None, 0.0, "KEYS"

        backdrop = screens.Backdrop()
        self.menu = screens.MenuScreen(self.fonts, backdrop)
        self.howto = screens.HowToScreen(self.fonts, backdrop)
        self.state = MENU
        if keyboard:
            self.start_game(webcam=False)

    # --- state changes -------------------------------------------------------

    def start_game(self, webcam):
        self.stop_controller()
        self.notice = ""
        if webcam:
            self.controller = start_hand_controller()
        self.begin_race()

    def begin_race(self):
        """Reset the game and run the 3, 2, 1, GO! countdown. The car cannot move until GO."""
        self.game.reset()
        self.countdown.reset()
        self.state = COUNTDOWN

    def stop_controller(self):
        if self.controller:
            self.controller.stop()
            self.controller = None

    def to_menu(self):
        self.stop_controller()
        self.state = MENU

    # --- main loop -----------------------------------------------------------

    def run(self):
        while self.running:
            dt = self.clock.tick(s.FPS) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                else:
                    self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        self.stop_controller()
        pygame.quit()

    def handle_event(self, event):
        if self.state == MENU:
            action = self.menu.handle_event(event)
            if action == screens.START:
                self.start_game(webcam=True)
            elif action == screens.KEYBOARD:
                self.start_game(webcam=False)
            elif action == screens.HOWTO:
                self.state = HOWTO
            elif action == screens.QUIT:
                self.running = False
        elif self.state == HOWTO:
            if self.howto.handle_event(event) == screens.BACK:
                self.state = MENU
        elif self.state in (COUNTDOWN, PLAY) and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.to_menu()
            elif event.key in (pygame.K_r, pygame.K_RETURN) and self.game.state == GAME_OVER:
                self.begin_race()

    def update(self, dt):
        if self.state == MENU:
            self.menu.update(dt)
        elif self.state == HOWTO:
            self.howto.update(dt)
        else:
            self.update_game(dt)

    def update_game(self, dt):
        if self.controller and self.controller.error:
            self.notice = f"{self.controller.error} - keyboard mode"
            self.stop_controller()
        self.preview = None
        self.angle, self.gesture = self.game.steer * 40, "KEYS"
        steer, throttle, lost = 0.0, 0.0, False
        ready = True
        if self.controller:
            controls, self.preview = self.controller.get()
            self.angle, self.gesture = controls.angle, controls.gesture
            steer, throttle, lost = controls.steer, controls.throttle, controls.hands_lost
            ready = self.preview is not None  # wait until the camera is running
        else:
            steer, throttle = keyboard_controls(pygame.key.get_pressed())
        if not ready:
            return

        if self.state == COUNTDOWN:
            begun = self.countdown.update(dt)
            if begun:
                self.sounds.play("go" if begun == "GO!" else "tick")
            if self.countdown.finished:
                self.state = PLAY
            return
        was_over = self.game.state == GAME_OVER
        self.game.update(dt, steer, throttle, lost)
        if self.game.state == GAME_OVER and not was_over:
            self.sounds.play("crash")

    def draw(self):
        if self.state == MENU:
            self.menu.draw(self.screen)
        elif self.state == HOWTO:
            self.howto.draw(self.screen)
        else:
            self.draw_game()

    def draw_game(self):
        f = self.fonts
        self.game.draw(self.screen, f.medium, f.title)
        draw_preview(self.screen, self.preview)
        self.hud.draw(self.screen, self.game, self.angle, self.gesture, self.controller is not None)
        if self.state == COUNTDOWN and (self.preview is not None or not self.controller):
            hint = "Make two fists to drive" if self.controller else "Press Up to drive"
            self.countdown.draw(self.screen, f, hint)
        if self.controller and self.preview is None:
            self.overlay("Starting camera...", f.medium, s.PLAY_HEIGHT // 2 + 80)
        if self.notice:
            self.overlay(self.notice, f.body, 30, (255, 150, 150))

    def overlay(self, text, font, y, color=(255, 255, 255)):
        image = font.render(text, True, color)
        rect = image.get_rect(center=(s.WIDTH // 2, y))
        shade = pygame.Surface((rect.width + 32, rect.height + 14), pygame.SRCALPHA)
        pygame.draw.rect(shade, (0, 0, 0, 160), shade.get_rect(), border_radius=10)
        self.screen.blit(shade, (rect.x - 16, rect.y - 7))
        self.screen.blit(image, rect)
