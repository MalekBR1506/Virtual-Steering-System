"""Webcam preview drawn in a corner of the game window."""
import pygame

from game import settings as s


def draw_preview(surface, rgb_frame, margin=10):
    """Draw an RGB numpy frame (height x width x 3) in the top-right corner."""
    if rgb_frame is None:
        return
    h, w = rgb_frame.shape[:2]
    # pygame surfaces from arrays are indexed (x, y), so swap the axes.
    image = pygame.surfarray.make_surface(rgb_frame.swapaxes(0, 1))
    pos = (s.WIDTH - w - margin, margin)
    surface.blit(image, pos)
    pygame.draw.rect(surface, (255, 255, 255), (*pos, w, h), 2)
