# Sound credits

## Engine loops (`engine/idle.wav`, `low.wav`, `mid.wav`, `high.wav`)

- Source: "racing car engine sound loops" by **domasx2**, OpenGameArt: https://opengameart.org/content/racing-car-engine-sound-loops
- License: **CC0 1.0** (public domain dedication): https://creativecommons.org/publicdomain/zero/1.0/
- The loops were cut from a real car recording ("start up car with seat belt warning beep", PDSounds, public domain). The files here are the original loops `loop_0`, `loop_1`, `loop_3` and `loop_5`, renamed. They are not modified.
- The game crossfades between them and pitch-shifts them in real time (see `game/engine_audio.py`).

## Tyre squeal (`tyres/squeal.wav`)

- Source: "car tire squeal skid loop" by **audible-edge (Tom Haigh)**, OpenGameArt: https://opengameart.org/content/car-tire-squeal-skid-loop
- License: **CC BY 3.0** (attribution required): https://creativecommons.org/licenses/by/3.0/
- Changes: converted from 96 kHz 24-bit to 22.05 kHz 16-bit and normalised. The game plays it at a changing volume and, for the sharp-turn scrub, a duller (low-passed) copy at very low volume.

Everything else (brake hiss, wind, whoosh, crash, countdown beeps and the menu music) is generated in code in `game/synth.py`.
