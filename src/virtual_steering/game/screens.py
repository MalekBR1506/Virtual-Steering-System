"""Start menu and How to play screens."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from virtual_steering.game import illustrations as art
from virtual_steering.game import settings as s
from virtual_steering.game import theme
from virtual_steering.game.entities import Car, Vehicle
from virtual_steering.game.hud import draw_wheel
from virtual_steering.game.preview import draw_status
from virtual_steering.game.road3d import Road3D
from virtual_steering.game.ui import Button, Menu

if TYPE_CHECKING:
    from virtual_steering.datatypes import Color, Frame
    from virtual_steering.game.theme import Fonts
    from virtual_steering.steering.calibration import Calibrator
    from virtual_steering.tracking.framing import Framing

START = "start"
KEYBOARD = "keyboard"
HOWTO = "howto"
RECALIBRATE = "recalibrate"
GAMEPAD = "gamepad"
SETTINGS = "settings"
DIFFICULTY = "difficulty"
DIFFICULTY_BACK = "difficulty_back"
QUIT = "quit"
BACK = "back"
SKIP = "skip"


class Backdrop:
    """The 3D road with a few cars drifting along, shown behind the menus."""

    def __init__(self) -> None:
        self.road = Road3D(height=s.HEIGHT)
        self.dist = 0.0
        self.speed = 330.0
        self.steer = 0.0
        self.throttle = 0.0
        self.player = Car(s.WIDTH / 2, s.PLAYER_Y, s.PLAYER_COLOR)
        colors = s.OBSTACLE_COLORS
        self.traffic = [
            Vehicle(i % s.LANES, 260 + i * 330, 200 + 40 * (i % 3), colors[i % len(colors)])
            for i in range(5)
        ]
        self.time = 0.0

    def update(self, dt: float) -> None:
        """Move the cars along."""
        self.time += dt
        self.dist += self.speed * dt
        self.steer = math.sin(self.time * 0.35) * 0.5
        self.player.x = s.WIDTH / 2 + math.sin(self.time * 0.35) * 70
        for v in self.traffic:
            v.dist += v.speed * dt
            if v.dist < self.dist - 150:
                v.dist = self.dist + 1700

    def draw(self, surface: pygame.Surface, darkness: int = 150) -> None:
        """Draw the road with a dark layer over it."""
        self.road.draw(surface, self)
        shade = pygame.Surface((s.WIDTH, s.HEIGHT), pygame.SRCALPHA)
        shade.fill((8, 10, 18, darkness))
        surface.blit(shade, (0, 0))


class MenuScreen:
    """The start menu."""

    def __init__(self, fonts: Fonts, backdrop: Backdrop) -> None:
        self.fonts = fonts
        self.backdrop = backdrop
        self.menu = Menu(
            [
                ("Start", START),
                ("Difficulty", DIFFICULTY),
                ("How to play", HOWTO),
                ("Recalibrate", RECALIBRATE),
                ("Control a PC game", GAMEPAD),
                ("Settings", SETTINGS),
                ("Keyboard mode", KEYBOARD),
                ("Quit", QUIT),
            ],
            center_x=s.WIDTH // 2,
            top=300,
            height=38,
            gap=6,
        )
        self.message = ""  # short note shown under the menu, e.g. "Calibration saved"
        self.message_time = 0.0
        self.message_color = theme.GOOD

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Return the chosen action, or None."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return QUIT
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            if self.menu.buttons[self.menu.index].action == DIFFICULTY:
                return DIFFICULTY_BACK if event.key == pygame.K_LEFT else DIFFICULTY
            return None
        return self.menu.handle_event(event)

    def set_difficulty(self, name: str) -> None:
        """Show the chosen difficulty on its menu button."""
        for button in self.menu.buttons:
            if button.action == DIFFICULTY:
                button.label = f"Difficulty: {name}"

    def show_message(self, text: str, seconds: float = 4.0, color: Color = theme.GOOD) -> None:
        """Show a short note under the menu."""
        self.message, self.message_time, self.message_color = text, seconds, color

    def update(self, dt: float) -> None:
        """Animate the backdrop and menu, and count down the message."""
        self.backdrop.update(dt)
        self.menu.update(dt)
        self.message_time = max(0.0, self.message_time - dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the menu."""
        f = self.fonts
        self.backdrop.draw(surface)
        bob = math.sin(self.backdrop.time * 2) * 4
        wheel_center = (s.WIDTH // 2, 112 + bob)
        draw_wheel(surface, wheel_center, 52, math.sin(self.backdrop.time * 1.2) * 25)
        theme.draw_text(
            surface, f.title, "VIRTUAL STEERING", theme.TEXT, (s.WIDTH // 2, 214), "center"
        )
        theme.draw_text(
            surface, f.medium, "Drive with your hands", theme.ACCENT, (s.WIDTH // 2, 268), "center"
        )
        self.menu.draw(surface, f.medium)
        if self.message_time > 0:
            theme.draw_text(
                surface,
                f.body,
                self.message,
                self.message_color,
                (s.WIDTH // 2, s.HEIGHT - 66),
                "center",
            )
        theme.draw_text(
            surface,
            f.small,
            "Up / Down: move     Enter: select     Esc: quit",
            theme.TEXT_DIM,
            (s.WIDTH // 2, s.HEIGHT - 34),
            "center",
        )


class CalibrationScreen:
    """Asks the user to hold their hands level and shows a progress ring."""

    PREVIEW = (400, 300)

    def __init__(self, fonts: Fonts, backdrop: Backdrop) -> None:
        self.fonts = fonts
        self.backdrop = backdrop

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Return SKIP when the player asks to skip, else None."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return BACK
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return SKIP
        return None

    def update(self, dt: float) -> None:
        """Animate the backdrop."""
        self.backdrop.update(dt)

    def draw(
        self,
        surface: pygame.Surface,
        calibrator: Calibrator,
        preview: Frame | None,
        can_skip: bool,
        framing: Framing | None = None,
    ) -> None:
        """Draw the camera picture, the progress and the framing hint."""
        f = self.fonts
        self.backdrop.draw(surface, darkness=205)
        c = s.WIDTH // 2
        theme.draw_text(surface, f.large, "Calibration", theme.TEXT, (c, 50), "center")
        theme.draw_text(
            surface,
            f.medium,
            "Hold your hands straight for 2 seconds",
            theme.ACCENT,
            (c, 100),
            "center",
        )
        frame = pygame.Rect(0, 0, *self.PREVIEW)
        frame.midtop = (c, 138)
        theme.draw_panel(surface, frame.inflate(16, 16), radius=14)
        if preview is not None:
            image = pygame.surfarray.make_surface(preview.swapaxes(0, 1))
            # keep the camera's proportions: never stretch or crop the picture
            scale = min(self.PREVIEW[0] / image.get_width(), self.PREVIEW[1] / image.get_height())
            size = (round(image.get_width() * scale), round(image.get_height() * scale))
            if image.get_size() != size:
                image = pygame.transform.smoothscale(image, size)
            surface.blit(image, image.get_rect(center=frame.center))
        else:
            theme.draw_text(
                surface, f.medium, "Starting camera...", theme.TEXT_DIM, frame.center, "center"
            )
        if framing is not None and preview is not None:
            draw_status(surface, f.small, framing, (c, 458), "midtop")
        color = theme.GOOD if calibrator.done or calibrator.elapsed > 0 else theme.WARN
        theme.draw_text(surface, f.medium, calibrator.message, color, (c, 506), "center")
        draw_ring(surface, (c, 590), 50, calibrator.progress, color)
        theme.draw_text(
            surface, f.body, f"{int(calibrator.progress * 100)}%", theme.TEXT, (c, 590), "center"
        )
        hint = "Esc: back      Enter: skip" if can_skip else "Esc: back"
        if can_skip:
            hint += " and use the saved calibration"
        theme.draw_text(surface, f.small, hint, theme.TEXT_DIM, (c, s.HEIGHT - 34), "center")


class GamepadScreen:
    """Shown while the hands control a virtual gamepad."""

    LINES = [
        ("Tilt your hands", "left stick (steering)"),
        ("Two fists", "right trigger (drive)"),
        ("Open a hand", "left trigger (brake)"),
    ]

    def __init__(self, fonts: Fonts, backdrop: Backdrop) -> None:
        self.fonts = fonts
        self.backdrop = backdrop

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Return BACK on Esc, else None."""
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return BACK
        return None

    def update(self, dt: float) -> None:
        """Animate the backdrop."""
        self.backdrop.update(dt)

    def draw(self, surface: pygame.Surface, state: tuple[float, float, float]) -> None:
        """`state` is (stick, left trigger, right trigger) as sent to the virtual gamepad."""
        f = self.fonts
        self.backdrop.draw(surface, darkness=200)
        c = s.WIDTH // 2
        theme.draw_text(surface, f.large, "Gamepad mode is on", theme.GOOD, (c, 60), "center")
        theme.draw_text(
            surface,
            f.body,
            "Your hands now control a virtual Xbox 360 controller.",
            theme.TEXT,
            (c, 116),
            "center",
        )
        theme.draw_text(
            surface,
            f.body,
            "Click on your game and choose the controller as input.",
            theme.TEXT_DIM,
            (c, 144),
            "center",
        )
        panel = pygame.Rect(0, 0, 640, 270)
        panel.midtop = (c, 190)
        theme.draw_panel(surface, panel, radius=16)
        stick, left, right = state
        values = [stick, right, left]
        for i, ((gesture, target), value) in enumerate(zip(self.LINES, values)):
            y = panel.y + 36 + i * 74
            theme.draw_text(surface, f.medium, gesture, theme.ACCENT, (panel.x + 30, y))
            theme.draw_text(surface, f.small, target, theme.TEXT_DIM, (panel.x + 30, y + 34))
            bar = pygame.Rect(panel.x + 330, y + 8, 270, 22)
            pygame.draw.rect(surface, (50, 54, 70), bar, border_radius=11)
            if i == 0:
                mid = bar.centerx
                span = int(abs(value) * bar.width / 2)
                fill = pygame.Rect(mid if value >= 0 else mid - span, bar.y, span, bar.height)
                pygame.draw.rect(surface, theme.ACCENT, fill, border_radius=11)
                pygame.draw.line(surface, theme.TEXT, (mid, bar.y - 4), (mid, bar.bottom + 4), 2)
            elif value > 0:
                fill = pygame.Rect(bar.x, bar.y, int(value * bar.width), bar.height)
                pygame.draw.rect(
                    surface, theme.GOOD if i == 1 else theme.BAD, fill, border_radius=11
                )
        theme.draw_text(
            surface,
            f.small,
            "A small preview window stays on top of your game.",
            theme.TEXT_DIM,
            (c, 500),
            "center",
        )
        theme.draw_text(
            surface,
            f.small,
            "Esc: stop and go back to the menu",
            theme.TEXT_DIM,
            (c, s.HEIGHT - 34),
            "center",
        )


def draw_ring(
    surface: pygame.Surface,
    center: tuple[float, float],
    radius: float,
    progress: float,
    color: Color,
    width: int = 10,
) -> None:
    """A ring that fills clockwise from the top as progress goes from 0 to 1."""
    cx, cy = center
    track = pygame.Surface((radius * 2 + 20, radius * 2 + 20), pygame.SRCALPHA)
    mid = (track.get_width() / 2, track.get_height() / 2)
    pygame.draw.circle(track, (255, 255, 255, 40), mid, radius, width)
    surface.blit(track, track.get_rect(center=center))
    progress = max(0.0, min(1.0, progress))
    if progress <= 0:
        return
    steps = max(2, int(120 * progress))
    outer, inner = [], []
    for i in range(steps + 1):
        a = -math.pi / 2 + 2 * math.pi * progress * i / steps
        cos, sin = math.cos(a), math.sin(a)
        outer.append((cx + cos * (radius + width / 2), cy + sin * (radius + width / 2)))
        inner.append((cx + cos * (radius - width / 2), cy + sin * (radius - width / 2)))
    pygame.draw.polygon(surface, color, outer + inner[::-1])


CARDS = [
    (
        "1  Hold a wheel",
        "Raise both hands in front of the camera as if gripping a wheel.",
        art.hold_wheel,
    ),
    (
        "2  Steer",
        "Tilt the wheel: right hand lower turns right, left hand lower turns left.",
        art.steer,
    ),
    (
        "3  Raise = faster",
        "Fists up: faster. Fists down: slower. Your starting height holds speed.",
        art.throttle,
    ),
    ("4  Open to brake", "Open a hand to brake.", art.brake),
    (
        "5  Stay in view",
        "Keep both hands in the camera view. No hands: the car slows down.",
        art.stay_in_view,
    ),
    ("6  Distance", "Sit about an arm's length (50 to 80 cm) from the camera.", art.distance),
    ("7  Good light", "Face a light source. Avoid strong light behind you.", art.lighting),
    (
        "8  No webcam?",
        "Use Keyboard mode: Left/Right steer, Up/Down faster/slower, Space brakes.",
        art.keyboard,
    ),
]


class HowToScreen:
    """The How to play pages."""

    def __init__(self, fonts: Fonts, backdrop: Backdrop) -> None:
        self.fonts = fonts
        self.backdrop = backdrop
        self.back = Button("Back", BACK, (s.WIDTH // 2 - 110, s.HEIGHT - 76, 220, 50))
        self.back.glow = 1.0

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Page with the arrow keys; return BACK to leave."""
        if event.type == pygame.KEYDOWN and event.key in (
            pygame.K_ESCAPE,
            pygame.K_RETURN,
            pygame.K_SPACE,
            pygame.K_BACKSPACE,
        ):
            return BACK
        if (
            event.type == pygame.MOUSEBUTTONUP
            and event.button == 1
            and self.back.rect.collidepoint(event.pos)
        ):
            return BACK
        return None

    def update(self, dt: float) -> None:
        """Animate the backdrop."""
        self.backdrop.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the current page."""
        f = self.fonts
        self.backdrop.draw(surface)
        theme.draw_text(surface, f.large, "How to play", theme.TEXT, (s.WIDTH // 2, 44), "center")
        cols, gap, margin = 4, 16, 30
        card_w = (s.WIDTH - 2 * margin - (cols - 1) * gap) // cols
        card_h = 270
        top = 84
        for i, (title, text, draw_art) in enumerate(CARDS):
            x = margin + (i % cols) * (card_w + gap)
            y = top + (i // cols) * (card_h + gap)
            theme.draw_panel(surface, (x, y, card_w, card_h))
            art_rect = pygame.Rect(x + 8, y + 10, card_w - 16, 120)
            pygame.draw.rect(surface, (30, 34, 48), art_rect, border_radius=10)
            draw_art(surface, art_rect)
            theme.draw_text(surface, f.body, title, theme.ACCENT, (x + 14, y + 142))
            self._wrap(surface, text, f.small, (x + 14, y + 172), card_w - 28)
        self.back.draw(surface, f.medium)

    @staticmethod
    def _wrap(
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        pos: tuple[float, float],
        width: int,
    ) -> None:
        line, y = "", pos[1]
        for word in text.split():
            trial = f"{line} {word}".strip()
            if font.size(trial)[0] > width:
                theme.draw_text(surface, font, line, theme.TEXT, (pos[0], y))
                line, y = word, y + 22
            else:
                line = trial
        theme.draw_text(surface, font, line, theme.TEXT, (pos[0], y))
