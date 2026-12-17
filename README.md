<h1 align="center">Virtual Steering System</h1>

<p align="center"><b>Drive a car with your bare hands.</b><br>
Real-time two-hand steering with OpenCV and MediaPipe, a pseudo-3D racing game, and a virtual gamepad for any PC racing game.</p>

<p align="center">
  <a href="https://github.com/MalekBR1506/Virtual-Steering-System/actions/workflows/ci.yml"><img src="https://github.com/MalekBR1506/Virtual-Steering-System/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/MalekBR1506/Virtual-Steering-System/releases/latest"><img src="https://img.shields.io/github/v/release/MalekBR1506/Virtual-Steering-System" alt="Release"></a>
  <a href="https://github.com/MalekBR1506/Virtual-Steering-System/releases"><img src="https://img.shields.io/github/downloads/MalekBR1506/Virtual-Steering-System/total" alt="Downloads"></a>
  <img src="https://img.shields.io/badge/python-3.10%20%E2%80%93%203.12-blue" alt="Python">
  <img src="https://img.shields.io/badge/platform-Windows-0078d4" alt="Platform: Windows">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-All%20rights%20reserved-red" alt="License"></a>
</p>

<p align="center"><img src="docs/screenshots/gameplay-keyboard.png" alt="Racing on the 3D road" width="720"></p>

- **Steer with your hands.** The angle between your two hands is the steering angle, and their height is the throttle.
- **Play any PC racing game.** Gamepad mode sends your hands to a virtual Xbox 360 controller.
- **Runs on any webcam.** No special hardware; a 720p laptop camera is enough.

<p align="center"><a href="https://github.com/MalekBR1506/Virtual-Steering-System/releases/latest"><b>Download for Windows</b></a></p>

**Quick start**

```bash
git clone https://github.com/MalekBR1506/Virtual-Steering-System.git
cd Virtual-Steering-System
pip install -e .
virtual-steering              # hand tracking
virtual-steering --keyboard   # no webcam
```

## Screenshots

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/gameplay-keyboard.png" alt="Racing on the 3D road" width="440"><br><sub><b>Racing on the 3D road</b></sub></td>
    <td align="center"><img src="docs/screenshots/menu.png" alt="Start screen" width="440"><br><sub><b>Start screen</b></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/how-to-play.png" alt="How to play" width="440"><br><sub><b>How to play</b></sub></td>
    <td align="center"><img src="docs/screenshots/calibration.png" alt="Calibration" width="440"><br><sub><b>Calibration</b></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/settings.png" alt="Camera and sound settings" width="440"><br><sub><b>Camera and sound settings</b></sub></td>
    <td align="center"><img src="docs/screenshots/game-over.png" alt="Game over" width="440"><br><sub><b>Game over</b></sub></td>
  </tr>
</table>

## Features

- Arcade-style pseudo-3D road with curves, hills, roadside trees, lamp posts and signs; traffic and your car are scaled by distance
- Calibration ("hold your hands straight for 2 seconds"): your own neutral angle and hand distance are saved and used for steering; Recalibrate from the menu
- Steering from the angle between your two hands: proportional, with a dead zone and smoothing, and the car straightens when your hands are level
- Analog throttle from hand height: grip with both fists, raise them to accelerate, lower them to slow down gently, hold them at your calibrated neutral height to keep the speed. Open a hand to brake; no hands and the car slows down ("Hands lost - place both hands in view")
- Steering wheel drawn between your hands in the webcam preview, and a matching wheel in the game HUD
- Realistic traffic: every car has its own speed, so braking lets them pull away and speeding up catches them
- Start screen, illustrated How to play, 3-2-1-GO countdown with sound, pause, restart and game over menus
- HUD with speed, score, distance, steering angle, gesture (DRIVE / BRAKE / NO HANDS) and a best score saved on your computer
- Wide camera view: the webcam opens at 1280x720 (or 640x480 if that is all it has) and the whole picture goes to the tracker, never cropped
- Framing guide on the preview: two hand zones, "Move back" when a hand touches the edge or is too close, "Good position" when both hands are fully visible
- Camera settings: finds the cameras that really work (scanned in the background), shows their real Windows names (e.g. "Integrated Webcam", "OBS Virtual Camera") with a small live preview, a Rescan button, and falls back to the first working camera if the saved one is gone
- Settings screen also has resolution, a Performance level (High / Balanced / Low), volume and sound on/off (saved)
- Keyboard mode for when there is no webcam
- Gamepad mode: use your hands in any PC racing game through a virtual Xbox controller (Windows)
- Recorded engine loops with gears and revs, soft tyre noise on hard braking, wind and road noise, passing-car whoosh, crash sound and menu music; volume slider and mute in Settings
- Webcam capture and hand tracking in separate threads with a latest-frame slot, so slow tracking never adds delay; F3 debug overlay with FPS, latency and tracking confidence
- Gesture evaluation script with a confusion matrix

## Setup

Requires Python 3.10 to 3.12 (MediaPipe support) and a webcam (optional).

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -e .
```

On first run the MediaPipe hand landmarker model (about 8 MB) is downloaded into `~/.virtual-steering-system/models/`.

## Run

```bash
virtual-steering              # start screen (or: python -m virtual_steering)
virtual-steering --keyboard   # skip the menu, keyboard mode
python tools/camera_demo.py   # webcam and landmarks only (press q to quit)
```

On the start screen choose **Start** for hand tracking (after a 2 second calibration, Enter skips it once you have calibrated) or **Keyboard mode**. If the webcam cannot be opened the game switches to keyboard mode and tells you why.

## Controls

| Hand gesture | Action |
| --- | --- |
| Tilt your hands like a wheel, right hand lower | Steer right |
| Tilt the other way, left hand lower | Steer left |
| Hands level | Straight |
| Fists at the calibrated neutral height | Hold the current speed |
| Fists raised | Accelerate, in proportion to how high |
| Fists lowered | Slow down gently |
| Open one or both hands | Brake |
| Hands out of view | Car slows down, "Hands lost" |

Tips: sit about an arm's length (50 to 80 cm) from the camera, keep both hands in view, and face a light source. The preview shows two hand zones and tells you to "Move back" if a hand touches the edge of the picture or is too close. If your camera is not the first one, or the picture looks cropped, open **Settings** from the menu: it lists only the cameras that open, by name, with a live preview of the selected one. Press **Rescan cameras** after plugging one in, then use **Check the picture**. Camera names come from the optional `pygrabber` package (Windows); without it the cameras are called "Camera 0", "Camera 1" and so on.

| Key | Action |
| --- | --- |
| Up / Down | Raise / lower the throttle, like raising or lowering the hands (keyboard mode) |
| Space | Brake (keyboard mode) |
| Left / Right | Steer (keyboard mode) |
| P or Esc | Pause |
| M | Mute / unmute |
| C | Webcam preview size: medium, large, small |
| F3 | Debug overlay (FPS, latency, tracking confidence) |
| R | Restart (with countdown) |
| Up / Down, Enter, mouse | Move through and pick menu items |

## Sound

- **Engine:** real recorded car engine loops (idle, low, mid and high revs) that are crossfaded and pitch-shifted as the revs change. A small five-gear model makes the revs rise, drop slightly at every gear change and rise again. A soft low-pass filter and a volume curve keep high speed from getting piercing.
- **Steering is silent**, like a real car. The only exception is a barely audible tyre scrub in a sharp turn at high speed.
- **Brakes:** light braking is almost silent (a faint hiss while the revs drop). Only hard braking at high speed brings in a tyre squeal that builds up with speed and braking time and fades away smoothly.
- All sounds fade in and out smoothly, so there are no clicks.
- **Ambient:** light wind and road noise that grows with speed, and a short whoosh when a car passes you
- A crash sound, 3, 2, 1, GO! beeps and looping music in the menus
- **Settings > Sound:** volume slider and on/off switch (saved). **M** also mutes. The loudest the game can get is capped well below full scale.

Sound credits:

| Sound | Source | License |
| --- | --- | --- |
| Engine loops (`assets/sounds/engine/`) | ["racing car engine sound loops" by domasx2](https://opengameart.org/content/racing-car-engine-sound-loops) on OpenGameArt, cut from a public domain car recording (PDSounds) | CC0 1.0 |
| Tyre squeal and scrub (`assets/sounds/tyres/squeal.wav`) | ["car tire squeal skid loop" by audible-edge (Tom Haigh)](https://opengameart.org/content/car-tire-squeal-skid-loop) on OpenGameArt, converted to 22.05 kHz 16-bit and trimmed to a seamless loop | CC BY 3.0 |
| Brake hiss, wind, whoosh, crash, beeps, music | Synthesized in code (`src/virtual_steering/game/synth.py`, plain numpy synthesis, noise only for the hiss, wind and whoosh) | Part of this project |

The credits are also in [assets/sounds/CREDITS.md](assets/sounds/CREDITS.md). If there is no audio device the game simply runs without sound.

## Control a PC game (gamepad mode)

Your hands can drive any PC racing game that supports an Xbox controller. Choose **Control a PC game**
in the menu: the program plugs in a virtual Xbox 360 controller and sends your hand controls to it.

| Hands | Controller |
|---|---|
| Tilt the hands (steer) | Left stick, left / right |
| Two fists (raised = more) | Right trigger (RT), about a third pressed at the neutral height |
| Open a hand (brake) | Left trigger (LT) |
| No hands | Everything released |

Setup (Windows only, once):

1. Install the [ViGEmBus driver](https://github.com/nefarius/ViGEmBus/releases) (it provides the virtual controller) and restart if the installer asks.
2. `pip install vgamepad` (already installed with the project on Windows). Its installer offers to install the ViGEmBus driver too if it is missing; to skip that, set `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` first.

Use it:

1. Start the program, choose **Control a PC game** and hold your hands straight for the calibration (Enter skips it if you calibrated before).
2. A small preview window stays on top of everything, showing your hands and the stick and trigger values being sent. The main window can stay in the background.
3. Start your racing game, open its controller settings and pick the "Xbox 360 Controller" (most games detect it automatically). Check that steering and the pedals respond.
4. To stop, press Esc in the main window, or press Q or close the preview window. The virtual controller is unplugged.

If something is missing, the menu tells you: "ViGEmBus driver not found" means step 1, "vgamepad is not installed" means step 2.
Tip: if the game sees a real controller as well, unplug it or select the virtual one in the game's settings.

## Evaluation

How well are the gestures recognised? `tools/eval/evaluate_gestures.py` runs the game's hand tracker and
control logic on recorded clips and reports the accuracy per gesture and a confusion matrix.

```
python tools/eval/record_clips.py          # film the clips (3 x 10 s per gesture), or add your own
python tools/eval/evaluate_gestures.py     # results go to docs/evaluation/
```

What to film and how is explained in [tools/eval/README.md](tools/eval/README.md).

The script writes `docs/evaluation/results.md` (accuracy, precision and recall per gesture), `results.json` and `confusion_matrix.png`.

## Architecture

```
camera -> tracking -> steering -> game
                          |
                          +-----> gamepad (virtual Xbox 360 controller)
```

- **tracking** reads the webcam and finds both hands with MediaPipe. It knows nothing about steering.
- **steering** turns hand positions into a steering angle and a throttle. It knows nothing about the camera.
- **runtime** runs capture and inference on background threads and hands the latest controls to the main thread.
- **game** is the Pygame racing game: road, traffic, HUD, menus and sound.
- **gamepad** sends the same controls to a virtual Xbox 360 controller for other games.

Packages only import downwards (tracking and steering import no other package); a test checks this.

## Project layout

```
src/virtual_steering/
  tracking/   webcam capture, MediaPipe hand detection, camera scan, shared camera service
  steering/   steering angle, calibration, smoothing, gesture detection, throttle, hands-to-controls mapping
  runtime/    threaded capture/inference loop that joins tracking and steering
  game/       pseudo-3D road, cars and traffic, game rules, HUD, menus, sound, app state machine
  gamepad/    virtual Xbox 360 controller output and its always-on-top preview window
tools/        benchmark, webcam demo, gesture evaluation and clip recorder
tests/        unit tests (no webcam needed)
```

## Development

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install               # optional: runs ruff, black and mypy before each commit
```

| Task | Command |
|---|---|
| Run the tests | `pytest` (add `--cov` for coverage) |
| Lint and import order | `ruff check .` |
| Formatting | `black --check .` (drop `--check` to fix) |
| Type check (strict) | `mypy` |
| Measure speed | `python tools/benchmark.py` |
| Build the Windows exe | `pip install pyinstaller` then `pyinstaller VirtualSteeringSystem.spec` |

CI runs lint, formatting, types and tests on every pull request. `main` is protected: all changes go through a pull request and are squash merged.

## Releases

Windows builds are published on the [Releases](https://github.com/MalekBR1506/Virtual-Steering-System/releases) page. Download the zip, extract it and run `VirtualSteeringSystem.exe`. See the [CHANGELOG](CHANGELOG.md).

## License

All rights reserved, see [LICENSE](LICENSE).

## Tech stack

Python, OpenCV, MediaPipe (HandLandmarker), Pygame, NumPy, pytest, ruff, black, mypy, PyInstaller, GitHub Actions.
