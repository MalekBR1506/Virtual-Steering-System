"""Run the driving game with hand tracking (default) or the keyboard."""
import argparse

import pygame

from game import settings as s
from game.game import GAME_OVER, Game
from game.preview import draw_preview


def keyboard_controls(keys):
    steer = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
    throttle = float(keys[pygame.K_UP]) - float(keys[pygame.K_DOWN])
    return steer, throttle


def start_hand_controller():
    """Start webcam tracking, or return None (with a message) if it is unavailable."""
    from tracking.controller import HandController
    try:
        controller = HandController()
    except RuntimeError as error:
        print(f"{error}. Falling back to keyboard controls.")
        return None
    controller.start()
    return controller


def main():
    parser = argparse.ArgumentParser(description="Virtual Steering System")
    parser.add_argument("--keyboard", action="store_true",
                        help="use the arrow keys instead of the webcam")
    args = parser.parse_args()

    controller = None if args.keyboard else start_hand_controller()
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
        preview = None
        if controller:
            controls, preview = controller.get()
            game.update(dt, controls.steer, controls.throttle, controls.hands_lost)
        else:
            steer, throttle = keyboard_controls(pygame.key.get_pressed())
            game.update(dt, steer, throttle)
        game.draw(screen, font, big_font)
        draw_preview(screen, preview)
        pygame.display.flip()
    if controller:
        controller.stop()
    pygame.quit()


if __name__ == "__main__":
    main()
