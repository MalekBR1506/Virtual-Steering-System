"""Small UI toolkit: buttons and a vertical menu with mouse and keyboard support."""
import pygame

from game import theme


class Button:
    def __init__(self, label, action, rect):
        self.label = label
        self.action = action
        self.rect = pygame.Rect(rect)
        self.glow = 0.0     # 0..1, animated highlight
        self.pressed = False

    def update(self, dt, selected):
        target = 1.0 if selected else 0.0
        self.glow += (target - self.glow) * min(1.0, dt * 14)

    def draw(self, surface, font):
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

    def __init__(self, items, center_x, top, width=340, height=56, gap=16):
        self.buttons = [
            Button(label, action, (center_x - width // 2, top + i * (height + gap), width, height))
            for i, (label, action) in enumerate(items)
        ]
        self.index = 0

    def handle_event(self, event):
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

    def update(self, dt):
        for i, button in enumerate(self.buttons):
            button.update(dt, i == self.index)

    def draw(self, surface, font):
        for button in self.buttons:
            button.draw(surface, font)
