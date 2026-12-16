"""Run the driving game with hand tracking (default) or the keyboard."""
import argparse

import pygame

from game import settings as s
from game.hud import draw_controls_hud
from game.game import GAME_OVER, PLAYING, Game
from game.preview import draw_preview

HELP_KEYBOARD = "K: webcam   Up: drive   Down: brake   Left/Right: steer   P: pause"
HELP_WEBCAM = "Both fists: drive   Open a hand: brake   K: keyboard   P: pause"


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
    rect = image.get_rect(midbottom=(s.WIDTH // 2, y))
    shade = pygame.Surface((rect.width + 16, rect.height + 6), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 150))
    screen.blit(shade, (rect.x - 8, rect.y - 3))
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
    font = pygame.font.SysFont("arial", 20, bold=True)
    small_font = pygame.font.SysFont("arial", 16, bold=True)
    big_font = pygame.font.SysFont("arial", 56, bold=True)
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

        game.draw(screen, font, big_font)
        draw_preview(screen, preview)
        draw_controls_hud(screen, font, game.steer, angle, gesture, game.speed_kmh)
        if paused:
            draw_overlay(screen, big_font, "PAUSED", s.HEIGHT // 2)
        if controller and preview is None:
            draw_overlay(screen, font, "Starting camera...", s.HEIGHT // 2 + 80)
        draw_overlay(screen, small_font, notice or (HELP_WEBCAM if controller else HELP_KEYBOARD),
                     s.HEIGHT - 8, (255, 150, 150) if notice else (255, 255, 255))
        pygame.display.flip()
    if controller:
        controller.stop()
    pygame.quit()


if __name__ == "__main__":
    main()
