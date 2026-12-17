"""The screens of the app and the actions of its in-game buttons."""

from __future__ import annotations

MENU = "menu"
HOWTO = "howto"
CALIBRATE = "calibrate"
GAMEPAD = "gamepad"
SETTINGS = "settings"
COUNTDOWN = "countdown"
PLAY = "play"
PAUSED = "paused"
OVER = "over"

# Screens that play the menu music, and screens that show the race.
MUSIC_STATES = (MENU, HOWTO, CALIBRATE, SETTINGS)
RACE_STATES = (COUNTDOWN, PLAY, PAUSED, OVER)

PAUSE, RESUME, RESTART, TO_MENU = "pause", "resume", "restart", "menu"
