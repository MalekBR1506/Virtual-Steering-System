# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

[Unreleased]: https://github.com/MalekBR1506/Virtual-Steering-System/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/MalekBR1506/Virtual-Steering-System/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/MalekBR1506/Virtual-Steering-System/releases/tag/v1.0.0
