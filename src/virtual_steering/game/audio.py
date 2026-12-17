"""Which sounds play on which screen."""

from __future__ import annotations

from typing import TYPE_CHECKING

from virtual_steering.game.states import COUNTDOWN, MUSIC_STATES, PLAY
from virtual_steering.steering.throttle import is_braking

if TYPE_CHECKING:
    from virtual_steering.game.game import Game
    from virtual_steering.game.sound import Sounds


def update_audio(sounds: Sounds, game: Game, state: str, dt: float) -> None:
    """Music in the menus; engine, tyres, wind and passing cars while driving."""
    sounds.set_music(state in MUSIC_STATES)
    if state not in (COUNTDOWN, PLAY):
        sounds.stop_engine()
        sounds.update_brakes(False, 0.0, dt)
        sounds.update_scrub(0.0, 0.0, dt)
        sounds.update_wind(0.0)
        return
    playing = state == PLAY
    ratio = game.speed_ratio if playing else 0.0
    sounds.update_engine(ratio, game.pedal if playing else 0.0, dt)
    braking = playing and is_braking(game.throttle) and not game.hands_lost
    sounds.update_brakes(braking, ratio, dt)
    sounds.update_scrub(game.steer if playing else 0.0, ratio, dt)
    sounds.update_wind(ratio)
    for closeness in game.passes if playing else ():
        sounds.whoosh(closeness)
