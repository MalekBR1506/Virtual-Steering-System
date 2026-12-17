"""Small UI toolkit: buttons and a vertical menu with mouse and keyboard support."""

from __future__ import annotations

import pygame
from pygame.event import Event
from pygame.font import Font
from pygame.surface import Surface

from virtual_steering.game import theme


class Button:
    """A button with a label that grows a little while selected."""

    def __init__(self, label: str, action: str, rect: tuple[int, int, int, int]) -> None:
        self.label = label
        self.action = action
        self.rect = pygame.Rect(rect)
        self.glow = 0.0  # 0..1, animated highlight
        self.pressed = False

    def update(self, dt: float, selected: bool) -> None:
        """Animate the selection highlight."""
        target = 1.0 if selected else 0.0
        self.glow += (target - self.glow) * min(1.0, dt * 14)

    def draw(self, surface: Surface, font: Font) -> None:
        """Draw the button."""
        rect = self.rect.copy()
        if self.pressed:
            rect = rect.inflate(-6, -4)
        g = self.glow
        fill = tuple(int(a + (b - a) * g) for a, b in zip((34, 38, 52), (60, 66, 92)))
        border = tuple(int(a + (b - a) * g) for a, b in zip((70, 76, 96), theme.ACCENT))
        shadow = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 90), shadow.get_rect(), border_radius=14)
        surface.blit(shadow, (rect.x + 2, rect.y + 4))
        pygame.draw.rect(surface, fill, rect, border_radius=14)
        pygame.draw.rect(surface, border, rect, 2, border_radius=14)
        color = theme.ACCENT if g > 0.5 else theme.TEXT
        theme.draw_text(surface, font, self.label, color, rect.center, "center")


class Menu:
    """A column of buttons. Up/Down/Enter or mouse to choose; handle_event returns an action."""

    def __init__(
        self,
        items: list[tuple[str, str]],
        center_x: int,
        top: int,
        width: int = 340,
        height: int = 56,
        gap: int = 16,
    ) -> None:
        self.buttons = [
            Button(label, action, (center_x - width // 2, top + i * (height + gap), width, height))
            for i, (label, action) in enumerate(items)
        ]
        self.index = 0

    def handle_event(self, event: Event) -> str | None:
        """Move with the arrows or the mouse; return the action of the chosen button, or None."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
                self.index = (self.index + 1) % len(self.buttons)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.index = (self.index - 1) % len(self.buttons)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return self.buttons[self.index].action
        elif event.type == pygame.MOUSEMOTION:
            for i, button in enumerate(self.buttons):
                if button.rect.collidepoint(event.pos):
                    self.index = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, button in enumerate(self.buttons):
                if button.rect.collidepoint(event.pos):
                    self.index = i
                    button.pressed = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            action = None
            for button in self.buttons:
                if button.pressed and button.rect.collidepoint(event.pos):
                    action = button.action
                button.pressed = False
            return action
        return None

    def update(self, dt: float) -> None:
        """Animate the buttons."""
        for i, button in enumerate(self.buttons):
            button.update(dt, i == self.index)

    def draw(self, surface: Surface, font: Font) -> None:
        """Draw the buttons."""
        for button in self.buttons:
            button.draw(surface, font)


class SoundButton:
    """Speaker icon that mutes and unmutes the sound."""

    def __init__(self, rect: tuple[int, int, int, int]) -> None:
        self.rect = pygame.Rect(rect)

    def hit(self, event: Event) -> bool:
        """True when the event is a click on the button."""
        return (
            event.type == pygame.MOUSEBUTTONUP
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )

    def draw(self, surface: Surface, muted: bool) -> None:
        """Draw the speaker icon, crossed out when muted."""
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        layer = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        pygame.draw.rect(
            layer, (14, 16, 24, 200 if hover else 150), layer.get_rect(), border_radius=10
        )
        w, h = self.rect.size
        color = theme.TEXT_DIM if muted else theme.TEXT
        cy = h / 2
        pygame.draw.polygon(
            layer,
            color,
            [
                (w * 0.22, cy - h * 0.12),
                (w * 0.36, cy - h * 0.12),
                (w * 0.54, cy - h * 0.28),
                (w * 0.54, cy + h * 0.28),
                (w * 0.36, cy + h * 0.12),
                (w * 0.22, cy + h * 0.12),
            ],
        )
        if muted:
            pygame.draw.line(
                layer, theme.BAD, (w * 0.62, cy - h * 0.18), (w * 0.84, cy + h * 0.18), 3
            )
            pygame.draw.line(
                layer, theme.BAD, (w * 0.62, cy + h * 0.18), (w * 0.84, cy - h * 0.18), 3
            )
        else:
            for r in (0.14, 0.26):
                box = pygame.Rect(0, 0, int(w * r * 2), int(h * r * 2.4))
                box.center = (int(w * 0.56), int(cy))
                pygame.draw.arc(layer, color, box, -0.9, 0.9, 2)
        surface.blit(layer, self.rect.topleft)
