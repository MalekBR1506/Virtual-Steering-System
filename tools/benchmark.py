"""Measure where the time goes: MediaPipe inference, game rendering and (optionally) a live camera.

Run from the project root:

    python tools/benchmark.py              # inference + rendering, no camera needed
    python tools/benchmark.py --camera 60  # also log the F3 metrics from the webcam for 60 s
"""

import argparse
import os
import time
from pathlib import Path

import cv2
import numpy as np


def summary(samples):
    ordered = sorted(samples)
    return ordered[len(ordered) // 2], ordered[int(len(ordered) * 0.95)]


def bench_inference(sizes=((1920, 1080), (1280, 720), (640, 360)), frames=120):
    """Time HandTracker.detect on a blank picture (the no-hand case, which is the slow one)."""
    from virtual_steering.tracking.hand_tracker import HandTracker

    tracker = HandTracker()
    stamp = [0]
    rng = np.random.default_rng(1)

    def detect(frame):
        stamp[0] += 33
        tracker.detect(frame, stamp[0])

    for width, height in sizes:
        small = rng.integers(60, 140, (height // 8, width // 8, 3), dtype=np.uint8)
        frame = cv2.resize(small, (width, height))
        for _ in range(10):
            detect(frame)
        times = []
        for _ in range(frames):
            began = time.perf_counter()
            detect(frame)
            times.append((time.perf_counter() - began) * 1000)
        median, p95 = summary(times)
        print(f"inference {width}x{height}: median {median:.1f} ms, p95 {p95:.1f} ms")
    tracker.close()


def bench_render(frames=300):
    """Time one game frame (update + draw) in a keyboard race at 70% speed."""
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ["VSS_SAVE_DIR"] = str(Path(os.environ.get("TEMP", ".")) / "vss_benchmark")
    from virtual_steering.game import app as app_module

    app = app_module.App(keyboard=True)
    for _ in range(190):
        app.update(1 / 60)
    app.game.speed = app.game.max_speed * 0.7
    updates, draws = [], []
    for i in range(frames + 60):
        began = time.perf_counter()
        app.update(1 / 60)
        middle = time.perf_counter()
        app.draw()
        end = time.perf_counter()
        if i >= 60:
            updates.append((middle - began) * 1000)
            draws.append((end - middle) * 1000)
    update, draw = sum(updates) / len(updates), sum(draws) / len(draws)
    print(
        f"render: update {update:.2f} ms + draw {draw:.2f} ms = {update + draw:.2f} ms "
        f"per frame (budget at 60 FPS: 16.7 ms)"
    )


def bench_camera(seconds):
    """Run the real capture + tracking pipeline and print the F3 metrics once a second."""
    from virtual_steering.runtime.hand_controller import HandController

    controller = HandController(0)
    controller.start()
    rows = []
    end = time.time() + seconds
    while time.time() < end:
        time.sleep(1.0)
        if controller.error:
            print("camera error:", controller.error)
            break
        controls, preview = controller.get()
        stats = controller.stats()
        rows.append(stats)
        print(
            f"capture {stats.capture_fps:5.1f} fps  tracking {stats.tracking_fps:5.1f} fps  "
            f"latency {stats.latency_ms:5.1f} ms  inference {stats.inference_ms:5.1f} ms  "
            f"dropped {stats.dropped}  size {stats.camera_size}"
        )
    controller.stop()
    if rows:

        def mean(name):
            return sum(getattr(r, name) for r in rows) / len(rows)

        print(
            f"average: capture {mean('capture_fps'):.1f} fps, tracking {mean('tracking_fps'):.1f}"
            f" fps, latency {mean('latency_ms'):.1f} ms, inference {mean('inference_ms'):.1f} ms"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--camera",
        type=int,
        metavar="SECONDS",
        help="also run the webcam pipeline for this many seconds",
    )
    args = parser.parse_args()
    bench_inference()
    bench_render()
    if args.camera:
        bench_camera(args.camera)


if __name__ == "__main__":
    main()
