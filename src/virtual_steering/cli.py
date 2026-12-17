"""Command line entry point: `virtual-steering` or `python -m virtual_steering`."""
import argparse

from virtual_steering.game.app import App


def main():
    """Parse the command line and run the game."""
    parser = argparse.ArgumentParser(prog="virtual-steering",
                                     description="Drive a car with your bare hands.")
    parser.add_argument("--keyboard", action="store_true",
                        help="skip the menu and start in keyboard mode")
    args = parser.parse_args()
    App(keyboard=args.keyboard).run()
