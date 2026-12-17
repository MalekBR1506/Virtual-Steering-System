import threading
import time

import numpy as np
import pygame
import pytest

from virtual_steering.game import app as app_module
from virtual_steering.game import debug
from virtual_steering.game.theme import Fonts
from virtual_steering.tracking.controller import HandController
from virtual_steering.tracking.hand_tracker import Hands
from virtual_steering.tracking.pipeline import Average, Frame, LatestFrame, RateMeter, Stats


def test_latest_frame_keeps_only_the_newest():
    slot = LatestFrame()
    for i in range(5):
        slot.put(Frame(None, i, i))
    assert slot.dropped == 4
    assert slot.get().seq == 4
    assert slot.get(timeout=0.01) is None          # taken: nothing left


def test_latest_frame_wakes_a_waiting_reader():
    slot = LatestFrame()
    got = []
    reader = threading.Thread(target=lambda: got.append(slot.get(timeout=2)))
    reader.start()
    time.sleep(0.05)
    slot.put(Frame(None, 1, 7))
    reader.join(timeout=2)
    assert got and got[0].seq == 7


def test_closing_releases_a_waiting_reader():
    slot = LatestFrame()
    done = []
    reader = threading.Thread(target=lambda: done.append(slot.get(timeout=5)))
    reader.start()
    slot.close()
    reader.join(timeout=1)
    assert done == [None]


def test_rate_meter():
    meter = RateMeter()
    assert meter.rate() == 0
    for i in range(10):
        meter.tick(now=i * 0.05)
    assert meter.rate(now=0.46) == pytest.approx(20, rel=0.01)
    assert meter.rate(now=5.0) == 0             # nothing for a while: stale


def test_average_moves_toward_new_values():
    avg = Average(smoothing=0.5)
    assert avg.add(10) == 10
    assert avg.add(20) == 15


class FakeCamera:
    """A camera that delivers a frame every few milliseconds."""

    def __init__(self, interval=0.005):
        self.interval = interval
        self.released = False
        self.count = 0

    def read(self):
        time.sleep(self.interval)
        self.count += 1
        return np.zeros((48, 64, 3), np.uint8)

    def release(self):
        self.released = True


class SlowTracker:
    def __init__(self, delay):
        self.delay = delay
        self.calls = 0
        self.closed = False

    def detect(self, frame, timestamp_ms):
        time.sleep(self.delay)
        self.calls += 1
        return Hands(confidence=0.9)

    def close(self):
        self.closed = True


def make_controller(camera, tracker):
    return HandController(camera_factory=lambda index, resolution=None: camera,
                          tracker_factory=lambda: tracker)


def test_slow_tracking_does_not_slow_the_camera_and_frames_are_dropped():
    camera, tracker = FakeCamera(0.005), SlowTracker(0.05)
    controller = make_controller(camera, tracker)
    controller.start()
    time.sleep(1.0)
    stats = controller.stats()
    controller.stop()
    # the camera ran at its own pace (~200 fps) while tracking managed ~20 fps
    assert camera.count > tracker.calls * 3
    assert stats.capture_fps > 80
    assert 5 < stats.tracking_fps < 40
    assert stats.dropped > 20
    assert camera.released and tracker.closed


def test_latency_stays_small_because_old_frames_are_dropped():
    camera, tracker = FakeCamera(0.005), SlowTracker(0.05)
    controller = make_controller(camera, tracker)
    controller.start()
    deadline = time.time() + 2
    while time.time() < deadline and controller.get()[1] is None:
        time.sleep(0.01)
    for _ in range(30):
        controller.get()
        time.sleep(0.03)
    stats = controller.stats()
    controller.stop()
    # about one inference (50 ms) plus a bit of waiting; a queue would grow this without limit
    assert 20 < stats.latency_ms < 250
    assert stats.inference_ms == pytest.approx(50, abs=25)
    assert stats.confidence == 0.9


def test_camera_error_is_reported():
    def broken(index, resolution=None):
        raise RuntimeError("Could not open webcam 0")

    controller = HandController(camera_factory=broken, tracker_factory=lambda: SlowTracker(0))
    controller.start()
    time.sleep(0.3)
    controller.stop()
    assert controller.error == "Could not open webcam 0"


def test_tracker_start_failure_is_reported():
    def broken():
        raise OSError("model missing")

    controller = HandController(camera_factory=lambda i, r=None: FakeCamera(),
                                tracker_factory=broken)
    controller.start()
    time.sleep(0.3)
    controller.stop()
    assert "model missing" in controller.error


def test_overlay_rows_and_colors():
    rows = debug.lines_for(60, None)
    assert [r[0] for r in rows] == ["Game", "Camera"]
    stats = Stats(30, 28, 80, 20, 0.93, 4)
    labels = [r[0] for r in debug.lines_for(58, stats)]
    assert labels == ["Game", "Camera", "Tracking", "Latency", "Inference", "Confidence",
                      "Dropped"]
    assert debug.level_color(300, 100, 200, higher_is_better=False) == debug.theme.BAD
    assert debug.level_color(60, 55, 30) == debug.theme.GOOD
    assert debug.lines_for(60, Stats())[5][1] == "no hands"


def test_f3_toggles_the_overlay_in_any_screen():
    app = app_module.App()
    f3 = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F3)
    assert not app.debug.visible
    app.handle_event(f3)
    assert app.debug.visible
    app.draw()
    app.state = app_module.HOWTO
    app.handle_event(f3)
    assert not app.debug.visible
    pygame.quit()


def test_overlay_draws_with_and_without_stats():
    pygame.init()
    surface = pygame.display.set_mode((960, 720))
    overlay = debug.DebugOverlay(Fonts())
    overlay.draw(surface, 60, None)                     # hidden: draws nothing
    overlay.toggle()
    overlay.draw(surface, 60, None)
    overlay.draw(surface, 45, Stats(30, 25, 90, 22, None, 3))
    pygame.quit()
