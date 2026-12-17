"""The application: menu, how to play and the game, wired together."""
import pygame

from virtual_steering.game import difficulty as modes
from virtual_steering.game import performance as levels
from virtual_steering.game import screens, storage, theme
from virtual_steering.game import settings as s
from virtual_steering.game.countdown import Countdown
from virtual_steering.game.debug import DebugOverlay
from virtual_steering.game.game import GAME_OVER, Game
from virtual_steering.game.hud import Hud
from virtual_steering.game.preview import PREVIEW_WIDTHS, draw_preview, draw_status, idle_framing
from virtual_steering.game import settings_screen
from virtual_steering.game.settings_screen import SettingsScreen
from virtual_steering.tracking.cameras import CameraScanner, choose_camera, scan
from virtual_steering.tracking.service import CameraService, ServicePreview
from virtual_steering.game.sound import Sounds
from virtual_steering.game.theme import Fonts
from virtual_steering.game.ui import Button, Menu, SoundButton
from virtual_steering.steering.calibration import Calibrator
from virtual_steering.steering.throttle import BRAKE as BRAKE_THROTTLE
from virtual_steering.steering.throttle import KeyboardThrottle, is_braking
from virtual_steering.tracking.webcam import parse_resolution

MENU = "menu"
HOWTO = "howto"
CALIBRATE = "calibrate"
GAMEPAD = "gamepad"
SETTINGS = "settings"
COUNTDOWN = "countdown"
PLAY = "play"
PAUSED = "paused"
OVER = "over"

# Actions of the in-game buttons and menus.
PAUSE, RESUME, RESTART, TO_MENU = "pause", "resume", "restart", "menu"

PANEL_W, PANEL_H = 420, 400
PANEL = pygame.Rect((s.WIDTH - PANEL_W) // 2, 90, PANEL_W, PANEL_H)


def keyboard_controls(keys):
    """(steer, up, down, brake): Up and Down act like raising and lowering the hands."""
    steer = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
    return steer, bool(keys[pygame.K_UP]), bool(keys[pygame.K_DOWN]), bool(keys[pygame.K_SPACE])


def create_gamepad():
    """A virtual Xbox 360 controller (raises GamepadUnavailable if that is not possible)."""
    from virtual_steering.gamepad.output import GamepadOutput
    return GamepadOutput()


def open_gamepad_preview():
    from virtual_steering.gamepad.preview import PreviewWindow
    return PreviewWindow()


def start_hand_controller():
    """Start webcam tracking in the background (the window opens right away)."""
    from virtual_steering.tracking.controller import HandController
    index, resolution = storage.load_camera()
    level = levels.by_name(storage.load_performance())
    controller = HandController(index, parse_resolution(resolution) or level.camera)
    controller.infer_width = level.infer_width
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
        self.difficulty = modes.by_name(storage.load_difficulty())
        self.game = Game(difficulty=self.difficulty)
        self.game.best = storage.load_best()
        self.countdown = Countdown()
        self.keyboard_throttle = KeyboardThrottle()
        self.sounds = Sounds(muted=storage.load_muted(), volume=storage.load_volume())
        self.sound_buttons = {
            "menu": SoundButton((s.WIDTH - 56, 14, 42, 42)),
            "game": SoundButton((s.WIDTH - 50, 254, 40, 40)),
        }
        self.toast, self.toast_time = "", 0.0
        self.debug = DebugOverlay(self.fonts)
        self.controller = None
        self.notice = ""
        self.running = True
        self.preview, self.angle, self.gesture = None, 0.0, "KEYS"

        backdrop = screens.Backdrop()
        self.menu = screens.MenuScreen(self.fonts, backdrop)
        self.menu.set_difficulty(self.difficulty.name)
        self.backdrop = backdrop
        self.performance = levels.by_name(storage.load_performance())
        self.apply_performance()
        self.howto = screens.HowToScreen(self.fonts, backdrop)
        self.calibration_screen = screens.CalibrationScreen(self.fonts, backdrop)
        self.gamepad_screen = screens.GamepadScreen(self.fonts, backdrop)
        camera_index, resolution = storage.load_camera()
        self.camera = CameraService(lambda: start_hand_controller())
        self.camera_preview = ServicePreview(self.show_camera_picture)
        self.scanner = CameraScanner(self.scan_cameras)
        self.scans_seen = 0
        self.settings_screen = SettingsScreen(
            self.fonts, backdrop, camera_index, resolution, on_change=self.save_settings,
            sounds=self.sounds, camera_name=storage.load_camera_name(), scanner=self.scanner,
            preview=self.camera_preview, performance=self.performance.name)
        if not keyboard:
            self.show_camera_picture()      # open the camera once, in the background
            self.scanner.start()
        self.preview_mode = min(max(0, int(storage.load_data().get("preview_size", 0) or 0)),
                                len(PREVIEW_WIDTHS) - 1)
        self.gamepad = None
        self.gamepad_window = None
        self.gamepad_state = (0.0, 0.0, 0.0)
        self.calibrator = Calibrator()
        self.calibration = storage.load_calibration()
        self.after_calibration = None   # what to do when calibration ends: "play" or "menu"
        self.cal_done_time = 0.0
        center = s.WIDTH // 2
        self.pause_menu = Menu([("Resume", RESUME), ("Restart", RESTART),
                                ("Back to menu", TO_MENU)], center, PANEL.y + 150, width=300)
        self.over_menu = Menu([("Restart", RESTART), ("Back to menu", TO_MENU)],
                              center, PANEL.y + 230, width=300)
        self.hud_buttons = [
            Button("Pause", PAUSE, (s.WIDTH - 250, 206, 115, 38)),
            Button("Restart", RESTART, (s.WIDTH - 125, 206, 115, 38)),
        ]
        self.fade = 0.0
        self.state = MENU
        if keyboard:
            self.start_game(webcam=False)

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, value):
        if getattr(self, "_state", None) not in (None, value):
            self.fade = 1.0   # quick fade-in on every screen change
        self._state = value

    # --- state changes -------------------------------------------------------

    def use_camera(self, tracking):
        """The shared camera (started if needed); `tracking` turns hand tracking on or off."""
        controller = self.camera.acquire((storage.load_camera(), self.performance.name))
        controller.tracking = tracking
        return controller

    def show_camera_picture(self):
        """The camera with tracking off: the picture only (menu and settings)."""
        return self.use_camera(False)

    def scan_cameras(self):
        """Runs in the scanner thread: list the cameras, without touching the open one."""
        self.camera.wait_opened(5.0)        # never probe a camera while it is being opened
        open_index = self.camera.open_index()
        return scan(skip=() if open_index is None else (open_index,))

    def rescan(self):
        self.settings_screen.message = ""
        self.settings_screen.cameras = []
        self.scanner.start()

    def check_scan(self):
        """When a scan has finished: list the cameras and switch if the saved one is gone."""
        if self.scanner.generation == self.scans_seen:
            return
        self.scans_seen = self.scanner.generation
        screen = self.settings_screen
        cameras = self.scanner.cameras
        if cameras:
            chosen, message = choose_camera(screen.camera_index, screen.camera_name, cameras)
            screen.select(chosen)
            if message:
                storage.save_camera(chosen.index, screen.resolution, name=chosen.name)
                screen.message = message
                if self.state == MENU:
                    self.menu.show_message(message, 6.0, theme.WARN)
            elif (chosen.index, chosen.name) != (storage.load_camera()[0],
                                                 storage.load_camera_name()):
                storage.save_camera(chosen.index, screen.resolution, name=chosen.name)
        else:
            screen.message = "No working camera found"
        screen.set_cameras(cameras)

    def apply_performance(self):
        """Give the road (game and menu background) the detail of the chosen level."""
        for road in (self.game.road, self.backdrop.road):
            road.set_detail(self.performance.road_segments, self.performance.scenery)

    def save_settings(self):
        screen = self.settings_screen
        if screen.performance != self.performance.name:
            self.performance = levels.by_name(screen.performance)
            storage.save_performance(self.performance.name)
            self.apply_performance()
        storage.save_camera(screen.camera_index, screen.resolution, name=screen.camera_name)
        storage.save_volume(self.sounds.volume)
        storage.save_muted(self.sounds.muted)

    def cycle_preview(self):
        """C: switch the webcam preview between medium, large and small."""
        self.preview_mode = (self.preview_mode + 1) % len(PREVIEW_WIDTHS)
        storage.update_data(preview_size=self.preview_mode)
        if self.controller:
            self.controller.preview_width = PREVIEW_WIDTHS[self.preview_mode]

    def start_game(self, webcam):
        self.release_controller()
        self.notice = ""
        if webcam:
            self.start_calibration("play")
        else:
            self.begin_race()

    def start_calibration(self, then):
        """Start the camera and ask the user to hold their hands straight."""
        self.controller = self.use_camera(True)
        self.controller.large_preview = True
        self.controller.preview_width = PREVIEW_WIDTHS[self.preview_mode]
        if self.calibration:
            self.controller.set_calibration(self.calibration)
        self.calibrator.reset()
        self.cal_done_time = 0.0
        self.after_calibration = then
        self.state = CALIBRATE

    def finish_calibration(self, use_new):
        """Leave the calibration screen, keeping the new (or the saved) calibration."""
        if use_new and self.calibrator.result:
            self.calibration = self.calibrator.result
            storage.save_calibration(self.calibration)
        if self.controller and self.calibration:
            self.controller.set_calibration(self.calibration)
        if self.after_calibration == "menu":
            self.to_menu()
            if use_new:
                self.menu.show_message("Calibration saved")
        elif self.after_calibration == "gamepad":
            self.begin_gamepad()
        else:
            if self.controller:
                self.controller.large_preview = False
            self.begin_race()

    def begin_gamepad(self):
        """Plug in the virtual controller and open the small preview window."""
        from virtual_steering.gamepad.output import GamepadUnavailable
        try:
            self.gamepad = create_gamepad()
        except GamepadUnavailable as error:
            self.to_menu()
            self.menu.show_message(str(error), 9.0, theme.BAD)
            return
        self.gamepad_window = open_gamepad_preview()
        self.gamepad_state = (0.0, 0.0, 0.0)
        self.state = GAMEPAD

    def stop_gamepad(self):
        if self.gamepad:
            self.gamepad.close()
            self.gamepad = None
        if self.gamepad_window:
            self.gamepad_window.close()
            self.gamepad_window = None

    def update_gamepad(self, dt):
        self.gamepad_screen.update(dt)
        if self.controller and self.controller.error:
            error = self.controller.error
            self.to_menu()
            self.menu.show_message(error, 9.0, theme.BAD)
            return
        controls, preview = self.controller.get()
        self.gamepad_state = self.gamepad.send(controls)
        self.gamepad_window.show(preview, self.gamepad_state, controls.gesture)
        if self.gamepad_window.closed:
            self.to_menu()

    def update_calibration(self, dt):
        if self.controller and self.controller.error:
            if self.after_calibration == "play":
                self.notice = f"{self.controller.error} - keyboard mode"
                self.release_controller()
                self.begin_race()
            else:
                error = self.controller.error
                self.to_menu()
                self.menu.show_message(error, 9.0, theme.BAD)
            return
        self.calibration_screen.update(dt)
        if self.calibrator.done:
            self.cal_done_time += dt
            if self.cal_done_time > 0.8:
                self.finish_calibration(True)
        elif self.controller:
            self.calibrator.update(self.controller.get_hands(), dt)

    def change_difficulty(self, step=1):
        """Move to the next (or previous) difficulty and remember it."""
        index = (modes.MODES.index(self.difficulty) + step) % len(modes.MODES)
        self.difficulty = modes.MODES[index]
        storage.save_difficulty(self.difficulty.name)
        self.menu.set_difficulty(self.difficulty.name)

    def begin_race(self):
        """Reset the game and run the 3, 2, 1, GO! countdown. The car cannot move until GO."""
        self.game.difficulty = self.difficulty
        self.game.reset()
        self.keyboard_throttle.reset()
        self.countdown.reset()
        self.pause_menu.index = 0
        self.over_menu.index = 0
        self.state = COUNTDOWN

    def release_controller(self):
        """Stop using the camera for hand tracking; the camera itself keeps running."""
        if self.controller:
            self.controller.tracking = False
            self.controller = None

    def to_menu(self):
        self.stop_gamepad()
        self.release_controller()
        self.state = MENU

    def pause(self):
        if self.state in (COUNTDOWN, PLAY):
            self.resume_state = self.state
            self.pause_menu.index = 0
            self.state = PAUSED

    def resume(self):
        if self.state == PAUSED:
            self.state = self.resume_state

    def do(self, action):
        """Run an action from a button or menu."""
        if action == PAUSE:
            self.pause()
        elif action == RESUME:
            self.resume()
        elif action == RESTART:
            self.begin_race()
        elif action == TO_MENU:
            self.to_menu()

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
        self.stop_gamepad()
        self.release_controller()
        self.camera.stop()
        self.sounds.stop_all()
        pygame.quit()

    def toggle_sound(self):
        muted = self.sounds.toggle_mute()
        storage.save_muted(muted)
        self.toast, self.toast_time = ("Sound off" if muted else "Sound on"), 1.5

    def sound_button(self):
        return self.sound_buttons["game" if self.state in (COUNTDOWN, PLAY, PAUSED, OVER)
                                  else "menu"]

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
            self.debug.toggle()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_m:
            self.toggle_sound()
        elif (event.type == pygame.KEYDOWN and event.key == pygame.K_c
              and self.state in (COUNTDOWN, PLAY, PAUSED, OVER)):
            self.cycle_preview()
        elif self.state != GAMEPAD and self.sound_button().hit(event):
            self.toggle_sound()
        elif self.state == MENU:
            self.handle_menu_event(event)
        elif self.state == HOWTO:
            if self.howto.handle_event(event) == screens.BACK:
                self.state = MENU
        elif self.state == CALIBRATE:
            action = self.calibration_screen.handle_event(event)
            if action == screens.BACK:
                self.to_menu()
            elif action == screens.SKIP and self.calibration:
                self.finish_calibration(False)
        elif self.state == GAMEPAD:
            if self.gamepad_screen.handle_event(event) == screens.BACK:
                self.to_menu()
        elif self.state == SETTINGS:
            action = self.settings_screen.handle_event(event)
            if action == settings_screen.BACK:
                self.state = MENU
            elif action == settings_screen.RESCAN:
                self.rescan()
            elif action == settings_screen.CHECK:
                self.notice = ""
                self.start_calibration("menu")
        elif self.state == PAUSED:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_p):
                self.resume()
            else:
                self.do(self.pause_menu.handle_event(event))
        elif self.state == OVER:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.begin_race()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.to_menu()
            else:
                self.do(self.over_menu.handle_event(event))
        else:
            self.handle_play_event(event)

    def handle_menu_event(self, event):
        action = self.menu.handle_event(event)
        if action == screens.START:
            self.start_game(webcam=True)
        elif action == screens.RECALIBRATE:
            self.notice = ""
            self.start_calibration("menu")
        elif action == screens.GAMEPAD:
            self.notice = ""
            self.start_calibration("gamepad")
        elif action == screens.KEYBOARD:
            self.start_game(webcam=False)
        elif action == screens.DIFFICULTY:
            self.change_difficulty(1)
        elif action == screens.DIFFICULTY_BACK:
            self.change_difficulty(-1)
        elif action == screens.HOWTO:
            self.state = HOWTO
        elif action == screens.SETTINGS:
            self.state = SETTINGS
            self.settings_screen.message = ""
            self.rescan()
        elif action == screens.QUIT:
            self.running = False

    def handle_play_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_p):
                self.pause()
            elif event.key == pygame.K_r:
                self.begin_race()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for button in self.hud_buttons:
                if button.rect.collidepoint(event.pos):
                    self.do(button.action)

    def update(self, dt):
        self.fade = max(0.0, self.fade - dt / 0.25)
        self.toast_time = max(0.0, self.toast_time - dt)
        self.update_audio(dt)
        self.check_scan()
        if self.state == MENU:
            self.menu.update(dt)
        elif self.state == HOWTO:
            self.howto.update(dt)
        elif self.state == CALIBRATE:
            self.update_calibration(dt)
        elif self.state == SETTINGS:
            self.settings_screen.update(dt)
        elif self.state == GAMEPAD:
            self.update_gamepad(dt)
        else:
            self.update_game(dt)

    def update_audio(self, dt=1 / 60):
        """Music in the menus; engine, tyres, wind and passing cars while driving."""
        sounds, game = self.sounds, self.game
        sounds.set_music(self.state in (MENU, HOWTO, CALIBRATE, SETTINGS))
        if self.state in (COUNTDOWN, PLAY):
            playing = self.state == PLAY
            ratio = game.speed_ratio if playing else 0.0
            sounds.update_engine(ratio, game.pedal if playing else 0.0, dt)
            braking = playing and is_braking(game.throttle) and not game.hands_lost
            sounds.update_brakes(braking, ratio, dt)
            sounds.update_scrub(game.steer if playing else 0.0, ratio, dt)
            sounds.update_wind(ratio)
            for closeness in game.passes if playing else ():
                sounds.whoosh(closeness)
        else:
            sounds.stop_engine()
            sounds.update_brakes(False, 0.0, dt)
            sounds.update_scrub(0.0, 0.0, dt)
            sounds.update_wind(0.0)

    def read_controls(self, dt=1 / 60):
        """Return (steer, throttle, hands_lost, ready) from the webcam or the keyboard."""
        if self.controller and self.controller.error:
            self.notice = f"{self.controller.error} - keyboard mode"
            self.release_controller()
        self.preview = None
        self.angle, self.gesture = self.game.steer * 40, "KEYS"
        if self.controller:
            controls, self.preview = self.controller.get()
            self.angle, self.gesture = controls.angle, controls.gesture
            # wait until the camera is running
            return (controls.steer, controls.throttle, controls.hands_lost,
                    self.preview is not None)
        steer, up, down, brake = keyboard_controls(pygame.key.get_pressed())
        throttle = self.keyboard_throttle.update(dt, up, down)
        return steer, BRAKE_THROTTLE if brake else throttle, False, True

    def update_game(self, dt):
        steer, throttle, lost, ready = self.read_controls(dt)
        mouse = pygame.mouse.get_pos()
        for button in self.hud_buttons:
            button.update(dt, button.rect.collidepoint(mouse))

        if self.state == PAUSED:
            self.pause_menu.update(dt)
        elif self.state == OVER:
            self.over_menu.update(dt)
        elif not ready:
            return
        elif self.state == COUNTDOWN:
            begun = self.countdown.update(dt)
            if begun:
                self.sounds.play("go" if begun == "GO!" else "tick")
            if self.countdown.finished:
                self.state = PLAY
        elif self.state == PLAY:
            self.game.update(dt, steer, throttle, lost)
            if self.game.state == GAME_OVER:
                self.finish_race()

    def finish_race(self):
        self.state = OVER
        self.sounds.play("crash")
        if self.game.new_best:
            storage.save_best(self.game.best)

    # --- drawing -------------------------------------------------------------

    def draw(self):
        if self.state == MENU:
            self.menu.draw(self.screen)
        elif self.state == HOWTO:
            self.howto.draw(self.screen)
        elif self.state == GAMEPAD:
            self.gamepad_screen.draw(self.screen, self.gamepad_state)
        elif self.state == SETTINGS:
            self.settings_screen.draw(self.screen)
        elif self.state == CALIBRATE:
            preview = self.controller.get()[1] if self.controller else None
            current = self.controller.get_framing() if self.controller else idle_framing()
            self.calibration_screen.draw(self.screen, self.calibrator, preview,
                                         can_skip=self.calibration is not None, framing=current)
        else:
            self.draw_game()
        if self.state != GAMEPAD:
            self.sound_button().draw(self.screen, self.sounds.muted)
        if self.toast_time > 0:
            self.overlay(self.toast, self.fonts.body, 76)
        stats = self.controller.stats() if self.controller else None
        self.debug.draw(self.screen, self.clock.get_fps(), stats)
        if self.fade > 0:
            veil = pygame.Surface((s.WIDTH, s.HEIGHT))
            veil.set_alpha(int(255 * self.fade * 0.8))
            self.screen.blit(veil, (0, 0))

    def draw_game(self):
        f = self.fonts
        self.game.draw(self.screen, f.medium, f.large)
        self.layout_hud(draw_preview(self.screen, self.preview))
        self.hud.draw(self.screen, self.game, self.angle, self.gesture, self.controller is not None)
        if self.state in (COUNTDOWN, PLAY):
            for button in self.hud_buttons:
                button.draw(self.screen, f.body)
        if self.state == COUNTDOWN and (self.preview is not None or not self.controller):
            hint = "Make two fists to drive" if self.controller else "Press Up to drive"
            self.countdown.draw(self.screen, f, hint)
        if self.controller and self.preview is None:
            self.overlay("Starting camera...", f.medium, s.PLAY_HEIGHT // 2 + 80)
        if self.notice:
            self.overlay(self.notice, f.body, 30, (255, 150, 150))
        if self.state == PAUSED:
            self.draw_dialog("PAUSED", self.pause_menu)
        elif self.state == OVER:
            self.draw_game_over()

    def layout_hud(self, preview_rect):
        """Place the framing status, the buttons and the sound icon under the camera picture."""
        bottom = preview_rect.bottom if preview_rect else 190
        y = bottom + 8
        if self.controller:
            current = self.controller.get_framing() if self.preview is not None else idle_framing()
            draw_status(self.screen, self.fonts.small, current, (s.WIDTH - 10, y))
            y += 38
        for button, x in zip(self.hud_buttons, (s.WIDTH - 250, s.WIDTH - 125)):
            button.rect.topleft = (x, y)
        self.sound_buttons["game"].rect.topleft = (s.WIDTH - 50, y + 48)

    def draw_dialog(self, title, menu):
        shade = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 140))
        self.screen.blit(shade, (0, 0))
        theme.draw_panel(self.screen, PANEL, radius=18)
        theme.draw_text(self.screen, self.fonts.large, title, theme.TEXT,
                        (PANEL.centerx, PANEL.y + 60), "center")
        menu.draw(self.screen, self.fonts.medium)

    def draw_game_over(self):
        f, g = self.fonts, self.game
        self.draw_dialog("GAME OVER", self.over_menu)
        c = PANEL.centerx
        theme.draw_text(self.screen, f.medium, f"Score  {int(g.score)}", theme.TEXT,
                        (c, PANEL.y + 112), "center")
        if g.new_best:
            theme.draw_text(self.screen, f.body, "NEW BEST!", theme.ACCENT,
                            (c, PANEL.y + 150), "center")
        else:
            theme.draw_text(self.screen, f.body, f"Best  {g.best}", theme.TEXT_DIM,
                            (c, PANEL.y + 150), "center")
        theme.draw_text(self.screen, f.small, f"Distance  {int(g.distance_m)} m", theme.TEXT_DIM,
                        (c, PANEL.y + 184), "center")
        theme.draw_text(self.screen, f.small, f"{g.difficulty.name}  -  level {g.level}",
                        theme.TEXT_DIM, (c, PANEL.y + 208), "center")

    def overlay(self, text, font, y, color=(255, 255, 255)):
        image = font.render(text, True, color)
        rect = image.get_rect(center=(s.WIDTH // 2, y))
        shade = pygame.Surface((rect.width + 32, rect.height + 14), pygame.SRCALPHA)
        pygame.draw.rect(shade, (0, 0, 0, 160), shade.get_rect(), border_radius=10)
        self.screen.blit(shade, (rect.x - 16, rect.y - 7))
        self.screen.blit(image, rect)
