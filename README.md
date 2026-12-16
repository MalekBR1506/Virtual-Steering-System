# Virtual Steering System

[![CI](https://github.com/MalekBR1506/Virtual-Steering-System/actions/workflows/ci.yml/badge.svg)](https://github.com/MalekBR1506/Virtual-Steering-System/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/MalekBR1506/Virtual-Steering-System)](https://github.com/MalekBR1506/Virtual-Steering-System/releases/latest)
![Python](https://img.shields.io/badge/python-3.10%20%E2%80%93%203.12-blue)
[![License](https://img.shields.io/badge/license-All%20rights%20reserved-red)](LICENSE)

Steer a car in a small top-down Pygame driving game by holding your hands up to the webcam like a steering wheel. Both hands are tracked in real time with OpenCV and MediaPipe; the angle of the line between them is the steering angle.

![Demo](docs/demo.gif)

> Demo GIF placeholder: record a short clip and save it as `docs/demo.gif`.

## Features

- Steering from the angle between your two hands, with smoothing and a dead zone so it does not jitter
- Open hands accelerate, fists brake
- When the hands are lost the car slows down and "Hands lost" is shown
- Scrolling four-lane road, obstacle cars, score, speed and best score, game over and restart
- Small webcam preview with hand landmarks and the current steering angle
- Keyboard fallback, switchable at any time

## Setup

Requires Python 3.10 to 3.12 (MediaPipe support) and a webcam.

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

On first run the MediaPipe hand landmarker model (about 8 MB) is downloaded into `models/`.

## Run

```bash
python main.py              # hand tracking
python main.py --keyboard   # start in keyboard mode
python -m tracking.demo     # webcam and landmarks only (press q to quit)
```

If no webcam can be opened the game starts in keyboard mode.

## Controls

| Hand gestures | Action |
| --- | --- |
| Tilt the line between your hands clockwise (right hand lower) | Steer right |
| Tilt it counter-clockwise (left hand lower) | Steer left |
| Both hands open | Accelerate |
| Both fists | Brake |
| Hands out of view | Car slows down, "Hands lost" |

Tips: keep both hands visible, palms facing the camera, and hold them at about the same height for straight driving.

| Key | Action |
| --- | --- |
| Left / Right | Steer (keyboard mode) |
| Up / Down | Accelerate / brake (keyboard mode) |
| K | Switch between webcam and keyboard |
| P | Pause |
| R or Enter | Restart after game over |
| Esc | Quit |

## Project layout

```
tracking/   webcam capture, MediaPipe hand detection, background controller thread
steering/   steering angle, smoothing, gesture detection, hands-to-controls mapping
game/       Pygame road, cars, game rules and webcam preview
tests/      unit tests (no webcam needed)
main.py     entry point
```

## Development

```bash
flake8 .
pytest
```

CI runs both on every pull request.

## Releases

Windows builds are published on the [Releases](https://github.com/MalekBR1506/Virtual-Steering-System/releases) page. Download the zip, extract it and run `VirtualSteeringSystem.exe`.

## License

All rights reserved, see [LICENSE](LICENSE).

## Tech stack

Python, OpenCV, MediaPipe (HandLandmarker), Pygame, NumPy, pytest, flake8, GitHub Actions.
