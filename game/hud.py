"""Control HUD: steering angle bar, current gesture and speed."""
import pygame

from game import settings as s

PANEL = pygame.Rect(10, s.HEIGHT - 120, 250, 100)
BAR = pygame.Rect(PANEL.x + 12, PANEL.y + 34, PANEL.width - 24, 16)
GESTURE_COLORS = {
    "DRIVE": (80, 220, 100),
    "BRAKE": (240, 90, 90),
    "HOLD": (240, 200, 60),
    "NO HANDS": (190, 190, 190),
    "KEYS": (120, 180, 255),
}


def draw_controls_hud(surface, font, steer, angle, gesture, speed_kmh):
    """Draw the panel. steer is -1..1, angle in degrees, gesture a label."""
    panel = pygame.Surface(PANEL.size, pygame.SRCALPHA)
    panel.fill((0, 0, 0, 160))
    surface.blit(panel, PANEL.topleft)

    white = (255, 255, 255)
    surface.blit(font.render(f"Steering {angle:+.0f}\N{DEGREE SIGN}", True, white),
                 (PANEL.x + 12, PANEL.y + 8))
    pygame.draw.rect(surface, (70, 70, 70), BAR, border_radius=6)
    half = BAR.width // 2
    fill = int(abs(steer) * half)
    left = BAR.centerx if steer >= 0 else BAR.centerx - fill
    pygame.draw.rect(surface, (255, 200, 0), (left, BAR.y, fill, BAR.height), border_radius=6)
    pygame.draw.line(surface, white, (BAR.centerx, BAR.y - 3), (BAR.centerx, BAR.bottom + 3), 2)

    color = GESTURE_COLORS.get(gesture, white)
    surface.blit(font.render("Gesture", True, white), (PANEL.x + 12, PANEL.y + 60))
    surface.blit(font.render(gesture, True, color), (PANEL.x + 100, PANEL.y + 60))
    surface.blit(font.render(f"{speed_kmh} km/h", True, white), (PANEL.x + 175, PANEL.y + 60))
