"""Run Virtual Steering System: python main.py"""
import argparse

from game.app import App


def main():
    parser = argparse.ArgumentParser(description="Virtual Steering System")
    parser.add_argument("--keyboard", action="store_true",
                        help="skip the menu and start in keyboard mode")
    args = parser.parse_args()
    App(keyboard=args.keyboard).run()


if __name__ == "__main__":
    main()
