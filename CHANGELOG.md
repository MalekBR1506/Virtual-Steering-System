# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

[Unreleased]: https://github.com/MalekBR1506/Virtual-Steering-System/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/MalekBR1506/Virtual-Steering-System/releases/tag/v1.0.0
