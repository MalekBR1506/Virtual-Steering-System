# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.3.0] - 2026-12-17

### Added
- Performance setting (High, Balanced, Low) in Settings. It changes the camera resolution used by Auto, the size of the frame given to hand tracking, and how far ahead and how detailed the road is drawn. The default follows the PC's processor (12 threads: High; Low roughly halves the frame time).
- tools/benchmark.py measures MediaPipe time per frame, render time per frame and, with --camera, the live capture and tracking metrics.
- HUD: a vertical throttle bar beside the steering wheel shows the pedal and a marker for where it holds the current speed; the speedometer stays at the right.
- Easy, Normal and Hard difficulty in the menu (top speed and traffic density), saved with the other settings. Within a race the difficulty rises gradually over time, shown as a level in the HUD.
- Analog throttle from hand height: while both hands grip, the average height of the hands sets the throttle. The calibrated neutral height holds the current speed, raised hands accelerate in proportion, lowered hands slow the car down gently. Dead zone, smoothing, and zones that adapt to your distance from the camera. An open hand still brakes.
- Calibration also measures and saves your neutral hand height.
- Keyboard mode: Up and Down raise and lower the throttle the same way (gradually, springing back to hold speed), Space brakes.
- Realistic acceleration: 0 to top speed in about 6 to 8 seconds with a curve that is strong at low speed and eases off near the top, a hold-speed pedal position that rises with speed, and natural engine braking when the throttle is low.

### Changed
- Internal: full type hints, checked by mypy in strict mode; ruff (lint and import order) and black (formatting) replace flake8; all run in CI and as pre-commit hooks (`pre-commit install`).
- Internal: docstrings on public modules, classes and functions; comments that only repeated the code were removed.
- Internal: app.py is split into screen states, sound selection, player input, overlays and camera handling modules; UI timing and positions moved to settings.py; tracking and steering no longer depend on each other (the new runtime package joins them), checked by a test.
- Project layout: the code lives in src/virtual_steering (tracking, steering, game, gamepad) with a single pyproject.toml. Start the game with `virtual-steering` or `python -m virtual_steering`; developer scripts moved to tools/. The hand landmarker model is downloaded to ~/.virtual-steering-system/models/.
- Rendering: rendered text, panels and steering wheel pictures and fog colours are cached between frames, about 20% less time per frame (6 ms to 4.6 ms in the benchmark).
- The camera is opened at 1280x720 at most (1080p only added delay and cost frame rate), asked for 30 FPS and a one-frame buffer. MediaPipe gets a frame 640 px wide while the preview keeps the full picture.
- The camera and hand tracker are opened once in the background at startup and shared by the menu, calibration, settings preview, race and gamepad mode. Changing screens no longer closes and reopens the camera, so Start, Recalibrate and Settings open instantly.
- The camera scan runs once in the background, skips the camera that is already open and, when Windows gives no device names, stops at the first missing index.
- How to play describes the height-based throttle (raise hands = faster, lower = slower, open hand = brake) with a new illustration; keyboard hint updated.
- The engine sound follows the pedal and not only the speed: revs and power rise when you press, drop when you lift.
- Old calibrations are asked for again once, because they do not contain the neutral height.
- Gamepad mode: the right trigger follows the hand height (about a third pressed at the neutral height).

## [1.2.0] - 2026-12-17

### Added
- Wide camera view: the webcam opens at its widest native mode (1920x1080, 1280x720, then 640x480) with a graceful fallback. The full, uncropped picture goes to MediaPipe.
- Framing guide on the camera preview and on the calibration screen: two hand zones, "Move back" when a hand touches the edge or is too close, "Good position" when both hands are fully visible.
- Press C to switch the webcam preview between medium (a third of the window), large and small (saved).
- Settings screen in the menu with camera, resolution, "Check the picture", volume and sound on/off (all saved).
- Camera detection: only the cameras that really open (indices 0 to 9) are listed, found in a background thread so the menu never freezes. On Windows they show their real DirectShow device names (via `pygrabber`), otherwise "Camera N".
- Small live preview of the selected camera in Settings and a "Rescan cameras" button (Settings also rescans when it opens).
- If the saved camera is gone the game switches to the first working one and shows a short message. A camera is recognised by name even when its number changed.
- Realistic engine sound from real recorded loops (idle, low, mid, high; CC0), crossfaded and pitch-shifted by the revs. A five-gear model makes the revs rise, drop slightly at every shift and rise again. A soft low-pass filter and a volume curve keep high speed from sounding harsh, and the master volume is capped.
- Brake sounds: light braking is almost silent (a faint hiss while the revs drop). Only hard braking at high speed makes a tyre squeal, from a real recording (CC BY 3.0), that builds up gradually and fades out smoothly.
- Steering is silent. Only a sharp turn at high speed adds a barely audible tyre scrub.
- Light wind and road noise that grows with speed, and a short whoosh when a car passes.
- Sound credits in the README and in `assets/sounds/CREDITS.md`.

### Changed
- The webcam preview keeps the camera's true aspect ratio instead of being squeezed to 4:3, in the game, on the calibration screen and in the gamepad preview window.
- The debug overlay (F3) shows the real camera resolution.
- The synthesized engine tone and the synthesized tyre screech are removed. Sounds fade out instead of cutting off when you mute or stop.
- README: clean two-column screenshots section (gameplay first) and no placeholder text. The evaluation results table appears once results exist.

### Fixed
- Sounds played in the wrong format: `pygame.init()` opened the audio mixer as 44.1 kHz stereo, but the game's mono 22.05 kHz sounds were played as if they were stereo, so they came out several times too fast and high. The game now opens the mixer in the format its sounds are made for.

## [1.1.0] - 2026-12-16

### Added
- Pseudo-3D arcade road: perspective, curves, hills, roadside trees, poles, signs and billboards, haze, and traffic scaled by distance. The physics are unchanged.
- Calibration screen after Start: hold both hands straight for 2 seconds (progress ring). The neutral angle and hand distance are saved and used for steering; Recalibrate in the menu.
- Debug overlay (F3): game FPS, camera and tracking FPS, end-to-end latency, inference time, hand-tracking confidence, dropped frames.
- Gesture evaluation: `eval/evaluate_gestures.py` (accuracy, per-gesture precision and recall, confusion matrix PNG), `eval/record_clips.py` to film test clips, and instructions in `eval/README.md`.
- Gamepad mode (Windows): the hands control a virtual Xbox 360 controller (steering to the left stick, drive to the right trigger, brake to the left trigger) so they work in any PC racing game. Menu option "Control a PC game", always-on-top preview window and a README section.
- Sound: engine whose pitch follows the speed, tyre screech when braking, crash sound, menu music and a mute toggle (M key or speaker icon, remembered). All audio is synthesised in code, no audio files.
- Start screen (Start, How to play, Recalibrate, Control a PC game, Keyboard mode, Quit) with mouse and keyboard navigation.
- Illustrated How to play screen.
- 3, 2, 1, GO! countdown with sound before every race; the car cannot move before GO.
- Pause and Restart buttons, pause dialog, game over dialog with Restart and Back to menu.
- Best score saved locally.
- Steering wheel drawn between the hands in the webcam preview and in the HUD (bottom center).
- New HUD layout: score, distance, best, controls help, steering bar, gesture and speed.
- Traffic with independent speeds; overtaking bonus.
- Screen fade transitions and a shared visual theme.

### Changed
- Traffic is spawned further ahead (hidden by the haze) and there are more cars, to suit the longer view of the 3D road.
- Webcam capture and MediaPipe inference run in separate threads connected by a latest-frame slot, so slow tracking drops old frames instead of adding delay.
- Controls now work like gripping a wheel: both fists drive, an open hand brakes, no hands slows the car.
- Steering is proportional with a response curve and returns to straight quickly when the hands are level.
- Everything is drawn relative to the player's speed; vehicles keep moving when the player brakes.
- Window is now 960x720; the game logic lives in an App with menu, countdown, play, pause and game over states.

### Fixed
- Documented and tested the mirroring convention: tilting the hands to the right steers right.

## [1.0.0] - 2026-12-16

### Added
- Webcam capture and two-hand tracking with MediaPipe, with a landmark preview.
- Steering from the angle of the line between both hands, with a dead zone and smoothing.
- Open hand / fist detection: both hands open accelerate, both fists brake.
- Top-down Pygame game: scrolling four-lane road, obstacle cars, score, speed, best score,
  game over and restart.
- HUD with a steering bar, current gesture and speed; webcam preview with the steering angle.
- "Hands lost" handling: the car slows down when both hands leave the view.
- Keyboard fallback (arrow keys), switchable with the K key; pause with P.
- Continuous integration with flake8, pytest and coverage; weekly Dependabot updates.
- Release workflow that publishes a Windows build on version tags.
- Issue and pull request templates.

[Unreleased]: https://github.com/MalekBR1506/Virtual-Steering-System/compare/v1.3.0...HEAD
[1.3.0]: https://github.com/MalekBR1506/Virtual-Steering-System/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/MalekBR1506/Virtual-Steering-System/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/MalekBR1506/Virtual-Steering-System/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/MalekBR1506/Virtual-Steering-System/releases/tag/v1.0.0
