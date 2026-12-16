"""Run the driving game with hand tracking (default) or the keyboard."""
import argparse

import pygame

from game import settings as s
from game.hud import Hud
from game.game import GAME_OVER, PLAYING, Game
from game.preview import draw_preview
from game.theme import Fonts


def keyboard_controls(keys):
    steer = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])
    throttle = float(keys[pygame.K_UP]) - float(keys[pygame.K_DOWN])
    return steer, throttle


def start_hand_controller():
    """Start webcam tracking in the background (the window opens right away)."""
    from tracking.controller import HandController
    controller = HandController()
    controller.start()
    return controller


def draw_overlay(screen, font, text, y, color=(255, 255, 255)):
    image = font.render(text, True, color)
    rect = image.get_rect(center=(s.WIDTH // 2, y))
    shade = pygame.Surface((rect.width + 32, rect.height + 14), pygame.SRCALPHA)
    pygame.draw.rect(shade, (0, 0, 0, 160), shade.get_rect(), border_radius=10)
    screen.blit(shade, (rect.x - 16, rect.y - 7))
    screen.blit(image, rect)


def main():
    parser = argparse.ArgumentParser(description="Virtual Steering System")
    parser.add_argument("--keyboard", action="store_true",
                        help="start with the arrow keys instead of the webcam")
    args = parser.parse_args()

    controller = None if args.keyboard else start_hand_controller()
    pygame.init()
    screen = pygame.display.set_mode((s.WIDTH, s.HEIGHT))
    pygame.display.set_caption("Virtual Steering System")
    clock = pygame.time.Clock()
    fonts = Fonts()
    hud = Hud(fonts)
    game = Game()
    paused = False
    notice = ""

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
                elif event.key == pygame.K_p and game.state == PLAYING:
                    paused = not paused
                elif event.key == pygame.K_k:
                    notice = ""
                    if controller:
                        controller.stop()
                        controller = None
                    else:
                        controller = start_hand_controller()

        if controller and controller.error:
            notice = f"{controller.error} - keyboard mode"
            controller.stop()
            controller = None

        preview = None
        angle, gesture = game.steer * 40, "KEYS"
        if controller:
            controls, preview = controller.get()
            angle, gesture = controls.angle, controls.gesture
            if not paused and preview is not None:  # wait until the camera is running
                game.update(dt, controls.steer, controls.throttle, controls.hands_lost)
        elif not paused:
            steer, throttle = keyboard_controls(pygame.key.get_pressed())
            game.update(dt, steer, throttle)

        game.draw(screen, fonts.medium, fonts.title)
        draw_preview(screen, preview)
        hud.draw(screen, game, angle, gesture, controller is not None)
        if paused:
            draw_overlay(screen, fonts.title, "PAUSED", s.PLAY_HEIGHT // 2)
        if controller and preview is None:
            draw_overlay(screen, fonts.medium, "Starting camera...", s.PLAY_HEIGHT // 2 + 80)
        if notice:
            draw_overlay(screen, fonts.body, notice, 30, (255, 150, 150))
        pygame.display.flip()
    if controller:
        controller.stop()
    pygame.quit()


if __name__ == "__main__":
    main()
