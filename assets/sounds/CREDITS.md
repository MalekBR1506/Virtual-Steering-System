# Sound credits

## Engine loops (`engine/idle.wav`, `low.wav`, `mid.wav`, `high.wav`)

- Source: "racing car engine sound loops" by **domasx2**, OpenGameArt: https://opengameart.org/content/racing-car-engine-sound-loops
- License: **CC0 1.0** (public domain dedication): https://creativecommons.org/publicdomain/zero/1.0/
- The loops were cut from a real car recording ("start up car with seat belt warning beep", PDSounds, public domain). The files here are the original loops `loop_0`, `loop_1`, `loop_3` and `loop_5`, renamed. They are not modified.
- The game crossfades between them and pitch-shifts them in real time (see `game/engine_audio.py`).

Everything else (tyre noise, wind, whoosh, crash, countdown beeps and the menu music) is generated in code in `game/synth.py`.
