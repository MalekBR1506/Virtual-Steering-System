"""Run the driving game. Arrow keys steer, Up accelerates, Down brakes."""
import pygame

from game import settings as s
from game.game import GAME_OVER, Game


def keyboard_controls(keys):
    steer = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
    throttle = float(keys[pygame.K_UP]) - float(keys[pygame.K_DOWN])
    return steer, throttle


def main():
    pygame.init()
    screen = pygame.display.set_mode((s.WIDTH, s.HEIGHT))
    pygame.display.set_caption("Virtual Steering System")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 20, bold=True)
    big_font = pygame.font.SysFont("arial", 56, bold=True)
    game = Game()

    running = True
    while running:
        dt = clock.tick(s.FPS) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in (pygame.K_r, pygame.K_RETURN) and game.state == GAME_OVER:
                    game.reset()
        steer, throttle = keyboard_controls(pygame.key.get_pressed())
        game.update(dt, steer, throttle)
        game.draw(screen, font, big_font)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
