"""The application: menu, how to play and the game, wired together."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from virtual_steering.game import difficulty as modes
from virtual_steering.game import performance as levels
from virtual_steering.game import screens, settings_screen, storage, theme
from virtual_steering.game import settings as s
from virtual_steering.game.audio import update_audio
from virtual_steering.game.camera_control import CameraControl
from virtual_steering.game.countdown import Countdown
from virtual_steering.game.debug import DebugOverlay
from virtual_steering.game.game import GAME_OVER, Game
from virtual_steering.game.hud import Hud
from virtual_steering.game.overlays import PANEL, draw_dialog, draw_game_over, draw_message
from virtual_steering.game.player_input import PlayerInput
from virtual_steering.game.preview import PREVIEW_WIDTHS, draw_preview, draw_status, idle_framing
from virtual_steering.game.settings_screen import SettingsScreen
from virtual_steering.game.sound import Sounds
from virtual_steering.game.states import (  # noqa: F401
    CALIBRATE,
    COUNTDOWN,
    GAMEPAD,
    HOWTO,
    MENU,
    OVER,
    PAUSE,
    PAUSED,
    PLAY,
    RACE_STATES,
    RESTART,
    RESUME,
    SETTINGS,
    TO_MENU,
)
from virtual_steering.game.theme import Fonts
from virtual_steering.game.ui import Button, Menu, SoundButton
from virtual_steering.steering.calibration import Calibrator
from virtual_steering.tracking.cameras import scan
from virtual_steering.tracking.webcam import parse_resolution

if TYPE_CHECKING:
    from virtual_steering.datatypes import Frame
    from virtual_steering.gamepad.output import GamepadOutput
    from virtual_steering.gamepad.preview import PreviewWindow
    from virtual_steering.runtime.hand_controller import HandController


def create_gamepad() -> GamepadOutput:
    """A virtual Xbox 360 controller (raises GamepadUnavailable if that is not possible)."""
    from virtual_steering.gamepad.output import GamepadOutput

    return GamepadOutput()


def open_gamepad_preview() -> PreviewWindow:
    """Open the small always-on-top window that shows what the virtual gamepad sends."""
    from virtual_steering.gamepad.preview import PreviewWindow

    return PreviewWindow()


def start_hand_controller() -> HandController:
    """Start webcam tracking in the background (the window opens right away)."""
    from virtual_steering.runtime.hand_controller import HandController

    index, resolution = storage.load_camera()
    level = levels.by_name(storage.load_performance())
    controller = HandController(index, parse_resolution(resolution) or level.camera)
    controller.infer_width = level.infer_width
    controller.start()
    return controller


class App:
    """The whole game: owns the window, the screens and the main loop."""

    def __init__(self, keyboard: bool = False) -> None:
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
        self.player_input = PlayerInput()
        self.sounds = Sounds(muted=storage.load_muted(), volume=storage.load_volume())
        self.sound_buttons = {
            "menu": SoundButton((s.WIDTH - 56, 14, 42, 42)),
            "game": SoundButton((s.WIDTH - 50, 254, 40, 40)),
        }
        self.toast = ""
        self.toast_time = 0.0
        self.debug = DebugOverlay(self.fonts)
        self.controller: HandController | None = None
        self.notice = ""
        self.running = True
        self.preview: Frame | None = None
        self.angle = 0.0
        self.gesture = "KEYS"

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
        self.cameras = CameraControl(
            start_controller=lambda: start_hand_controller(),
            scan=lambda skip: scan(skip=skip),
            key=lambda: (storage.load_camera(), self.performance.name),
        )
        self.camera = self.cameras.service
        self.scanner = self.cameras.scanner
        self.camera_preview = self.cameras.preview
        self.settings_screen = SettingsScreen(
            self.fonts,
            backdrop,
            camera_index,
            resolution,
            on_change=self.save_settings,
            sounds=self.sounds,
            camera_name=storage.load_camera_name(),
            scanner=self.scanner,
            preview=self.camera_preview,
            performance=self.performance.name,
        )
        if not keyboard:
            self.cameras.show_picture()  # open the camera once, in the background
            self.scanner.start()
        self.preview_mode = min(
            max(0, int(storage.load_data().get("preview_size", 0) or 0)), len(PREVIEW_WIDTHS) - 1
        )
        self.gamepad: GamepadOutput | None = None
        self.gamepad_window: PreviewWindow | None = None
        self.gamepad_state = (0.0, 0.0, 0.0)
        self.calibrator = Calibrator()
        self.calibration = storage.load_calibration()
        self.after_calibration: str | None = (
            None  # what to do when calibration ends: "play" or "menu"
        )
        self.cal_done_time = 0.0
        center = s.WIDTH // 2
        self.pause_menu = Menu(
            [("Resume", RESUME), ("Restart", RESTART), ("Back to menu", TO_MENU)],
            center,
            PANEL.y + 150,
            width=300,
        )
        self.over_menu = Menu(
            [("Restart", RESTART), ("Back to menu", TO_MENU)], center, PANEL.y + 230, width=300
        )
        self.hud_buttons = [
            Button("Pause", PAUSE, (s.WIDTH - 250, 206, 115, 38)),
            Button("Restart", RESTART, (s.WIDTH - 125, 206, 115, 38)),
        ]
        self.fade = 0.0
        self.state = MENU
        if keyboard:
            self.start_game(webcam=False)

    @property
    def state(self) -> str:
        """The current screen or game state (one of the constants in game.states)."""
        return self._state

    @state.setter
    def state(self, value: str) -> None:
        """The current screen or game state (one of the constants in game.states)."""
        if getattr(self, "_state", None) not in (None, value):
            self.fade = 1.0  # quick fade-in on every screen change
        self._state = value

    def rescan(self) -> None:
        """Look for cameras again."""
        self.cameras.rescan(self.settings_screen)

    def check_scan(self) -> None:
        """When a scan has finished: list the cameras and say so if the saved one is gone."""
        message = self.cameras.check_scan(self.settings_screen)
        if message and self.state == MENU:
            self.menu.show_message(message, 6.0, theme.WARN)

    def apply_performance(self) -> None:
        """Give the road (game and menu background) the detail of the chosen level."""
        for road in (self.game.road, self.backdrop.road):
            road.set_detail(self.performance.road_segments, self.performance.scenery)

    def save_settings(self) -> None:
        """Save the camera, resolution and performance chosen on the settings screen."""
        screen = self.settings_screen
        if screen.performance != self.performance.name:
            self.performance = levels.by_name(screen.performance)
            storage.save_performance(self.performance.name)
            self.apply_performance()
        storage.save_camera(screen.camera_index, screen.resolution, name=screen.camera_name)
        storage.save_volume(self.sounds.volume)
        storage.save_muted(self.sounds.muted)

    def cycle_preview(self) -> None:
        """C: switch the webcam preview between medium, large and small."""
        self.preview_mode = (self.preview_mode + 1) % len(PREVIEW_WIDTHS)
        storage.update_data(preview_size=self.preview_mode)
        if self.controller:
            self.controller.preview_width = PREVIEW_WIDTHS[self.preview_mode]

    def start_game(self, webcam: bool) -> None:
        """Start a race. `webcam=False` plays with the keyboard."""
        self.release_controller()
        self.notice = ""
        if webcam:
            self.start_calibration("play")
        else:
            self.begin_race()

    def start_calibration(self, then: str) -> None:
        """Start the camera and ask the user to hold their hands straight."""
        self.controller = self.cameras.use(True)
        self.controller.large_preview = True
        self.controller.preview_width = PREVIEW_WIDTHS[self.preview_mode]
        if self.calibration:
            self.controller.set_calibration(self.calibration)
        self.calibrator.reset()
        self.cal_done_time = 0.0
        self.after_calibration = then
        self.state = CALIBRATE

    def finish_calibration(self, use_new: bool) -> None:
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

    def begin_gamepad(self) -> None:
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

    def stop_gamepad(self) -> None:
        """Unplug the virtual controller and close its preview window."""
        if self.gamepad:
            self.gamepad.close()
            self.gamepad = None
        if self.gamepad_window:
            self.gamepad_window.close()
            self.gamepad_window = None

    def update_gamepad(self, dt: float) -> None:
        """Send the hand controls to the virtual gamepad for one frame."""
        self.gamepad_screen.update(dt)
        if self.controller and self.controller.error:
            error = self.controller.error
            self.to_menu()
            self.menu.show_message(error, 9.0, theme.BAD)
            return
        if self.controller is None or self.gamepad is None or self.gamepad_window is None:
            return
        controls, preview = self.controller.get()
        self.gamepad_state = self.gamepad.send(controls)
        self.gamepad_window.show(preview, self.gamepad_state, controls.gesture)
        if self.gamepad_window.closed:
            self.to_menu()

    def update_calibration(self, dt: float) -> None:
        """Feed the calibration screen and finish it once the hands were held steady."""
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

    def change_difficulty(self, step: int = 1) -> None:
        """Move to the next (or previous) difficulty and remember it."""
        index = (modes.MODES.index(self.difficulty) + step) % len(modes.MODES)
        self.difficulty = modes.MODES[index]
        storage.save_difficulty(self.difficulty.name)
        self.menu.set_difficulty(self.difficulty.name)

    def begin_race(self) -> None:
        """Reset the game and run the 3, 2, 1, GO! countdown. The car cannot move until GO."""
        self.game.difficulty = self.difficulty
        self.game.reset()
        self.player_input.reset()
        self.countdown.reset()
        self.pause_menu.index = 0
        self.over_menu.index = 0
        self.state = COUNTDOWN

    def release_controller(self) -> None:
        """Stop using the camera for hand tracking; the camera itself keeps running."""
        if self.controller:
            self.controller.tracking = False
            self.controller = None

    def to_menu(self) -> None:
        """Go back to the start menu and stop using the camera for tracking."""
        self.stop_gamepad()
        self.release_controller()
        self.state = MENU

    def pause(self) -> None:
        """Pause the race."""
        if self.state in (COUNTDOWN, PLAY):
            self.resume_state = self.state
            self.pause_menu.index = 0
            self.state = PAUSED

    def resume(self) -> None:
        """Continue a paused race."""
        if self.state == PAUSED:
            self.state = self.resume_state

    def _do_if(self, action: str | None) -> None:
        if action is not None:
            self.do(action)

    def do(self, action: str) -> None:
        """Run an action from a button or menu."""
        if action == PAUSE:
            self.pause()
        elif action == RESUME:
            self.resume()
        elif action == RESTART:
            self.begin_race()
        elif action == TO_MENU:
            self.to_menu()

    def run(self) -> None:
        """Run the main loop until the player quits."""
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
        self.cameras.stop()
        self.sounds.stop_all()
        pygame.quit()

    def toggle_sound(self) -> None:
        """Mute or unmute and show a short message about it."""
        muted = self.sounds.toggle_mute()
        storage.save_muted(muted)
        self.toast, self.toast_time = ("Sound off" if muted else "Sound on"), s.TOAST_SECONDS

    def sound_button(self) -> SoundButton:
        """The sound button of the current screen (the menu and the race place it differently)."""
        return self.sound_buttons["game" if self.state in RACE_STATES else "menu"]

    def handle_event(self, event: pygame.event.Event) -> None:
        """Route one pygame event to the screen that is showing."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
            self.debug.toggle()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_m:
            self.toggle_sound()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_c and self.state in RACE_STATES:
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
                self._do_if(self.pause_menu.handle_event(event))
        elif self.state == OVER:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.begin_race()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.to_menu()
            else:
                self._do_if(self.over_menu.handle_event(event))
        else:
            self.handle_play_event(event)

    def handle_menu_event(self, event: pygame.event.Event) -> None:
        """Handle an event on the menu-like screens (menu, settings, how to play...)."""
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

    def handle_play_event(self, event: pygame.event.Event) -> None:
        """Handle an event during a race (pause, restart and the game over menu)."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_p):
                self.pause()
            elif event.key == pygame.K_r:
                self.begin_race()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for button in self.hud_buttons:
                if button.rect.collidepoint(event.pos):
                    self.do(button.action)

    def update(self, dt: float) -> None:
        """Advance the current screen or race by dt seconds."""
        self.fade = max(0.0, self.fade - dt / s.FADE_SECONDS)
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

    def update_audio(self, dt: float = 1 / 60) -> None:
        """Update the sounds for the current state."""
        update_audio(self.sounds, self.game, self.state, dt)

    def read_controls(self, dt: float = 1 / 60) -> tuple[float, float, bool, bool]:
        """Return (steer, throttle, hands_lost, ready) from the webcam or the keyboard."""
        if self.controller and self.controller.error:
            self.notice = f"{self.controller.error} - keyboard mode"
            self.release_controller()
        reading = self.player_input.read(self.controller, self.game.steer, dt)
        self.preview, self.angle, self.gesture = reading.preview, reading.angle, reading.gesture
        return reading.steer, reading.throttle, reading.hands_lost, reading.ready

    def update_game(self, dt: float) -> None:
        """Advance the race by dt seconds: read the player, move the car and handle a crash."""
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

    def finish_race(self) -> None:
        """End the race: save a new best score and show the game over screen."""
        self.state = OVER
        self.sounds.play("crash")
        if self.game.new_best:
            storage.save_best(self.game.best)

    def draw(self) -> None:
        """Draw the current screen, then the overlays that sit on top of every screen."""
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
            self.calibration_screen.draw(
                self.screen,
                self.calibrator,
                preview,
                can_skip=self.calibration is not None,
                framing=current,
            )
        else:
            self.draw_game()
        if self.state != GAMEPAD:
            self.sound_button().draw(self.screen, self.sounds.muted)
        if self.toast_time > 0:
            draw_message(self.screen, self.toast, self.fonts.body, s.TOAST_Y)
        stats = self.controller.stats() if self.controller else None
        self.debug.draw(self.screen, self.clock.get_fps(), stats)
        if self.fade > 0:
            veil = pygame.Surface((s.WIDTH, s.HEIGHT))
            veil.set_alpha(int(255 * self.fade * s.FADE_DARKNESS))
            self.screen.blit(veil, (0, 0))

    def draw_game(self) -> None:
        """Draw the race: road, car, HUD and the camera picture."""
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
            draw_message(self.screen, "Starting camera...", f.medium, s.PLAY_HEIGHT // 2 + 80)
        if self.notice:
            draw_message(self.screen, self.notice, f.body, s.NOTICE_Y, s.HUD_NOTICE_COLOR)
        if self.state == PAUSED:
            draw_dialog(self.screen, self.fonts, "PAUSED", self.pause_menu)
        elif self.state == OVER:
            draw_game_over(self.screen, self.fonts, self.over_menu, self.game)

    def layout_hud(self, preview_rect: pygame.Rect | None) -> None:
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
