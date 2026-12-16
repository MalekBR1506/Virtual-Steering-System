"""Scrolling road drawing."""
import pygame

from game import settings as s

DASH_LENGTH = 40
DASH_GAP = 40


class Road:
    def __init__(self):
        self.offset = 0.0

    def update(self, distance):
        """Scroll the road by `distance` pixels."""
        self.offset = (self.offset + distance) % (DASH_LENGTH + DASH_GAP)

    def draw(self, surface):
        surface.fill(s.GRASS)
        road = pygame.Rect(s.ROAD_LEFT, 0, s.ROAD_WIDTH, s.HEIGHT)
        pygame.draw.rect(surface, s.ASPHALT, road)
        pygame.draw.line(surface, s.EDGE, (s.ROAD_LEFT, 0), (s.ROAD_LEFT, s.HEIGHT), 5)
        pygame.draw.line(surface, s.EDGE, (s.ROAD_RIGHT, 0), (s.ROAD_RIGHT, s.HEIGHT), 5)
        step = DASH_LENGTH + DASH_GAP
        for lane in range(1, s.LANES):
            x = s.ROAD_LEFT + lane * s.LANE_WIDTH
            y = self.offset - step
            while y < s.HEIGHT:
                pygame.draw.line(surface, s.LINE, (x, y), (x, y + DASH_LENGTH), 3)
                y += step
