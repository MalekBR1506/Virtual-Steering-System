"""Record test clips for the gesture evaluation with your webcam.

    python tools/eval/record_clips.py

For every gesture and take it shows what to do, waits for SPACE, counts down
3-2-1 and records 10 seconds into tools/eval/data/<gesture>/. Press Q to stop.
The picture is mirrored, like in the game.
"""

import sys
import time
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]

SECONDS = 10
COUNTDOWN = 3
TAKES = {
    "drive": [
        "BOTH HANDS CLOSED (fists), like gripping a wheel",
        "Fists again, hands closer to the camera",
        "Fists again, tilt the hands left and right slowly",
    ],
    "brake": [
        "BOTH HANDS OPEN, fingers spread",
        "RIGHT hand open, LEFT hand a fist",
        "LEFT hand open, RIGHT hand a fist",
    ],
    "hold": [
        "BOTH hands half closed: only index and middle finger out",
        "Same, hands closer to the camera",
        "Same, tilt the hands left and right slowly",
    ],
    "none": [
        "NO HANDS in view (sit still, arms down)",
        "NO HANDS, move around in your chair",
        "NO HANDS, but change the light (lamp on / off)",
    ],
}


def plan(data_dir, takes=TAKES):
    """[(label, instruction, output path)] for every take that does not exist yet."""
    todo = []
    for label, instructions in takes.items():
        for number, text in enumerate(instructions, 1):
            path = Path(data_dir) / label / f"{label}_{number}.mp4"
            if not path.exists():
                todo.append((label, text, path))
    return todo


def put_text(frame, text, y, color=(255, 255, 255), scale=0.7):
    cv2.putText(frame, text, (12, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4)
    cv2.putText(frame, text, (12, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2)


def main():
    from virtual_steering.tracking.webcam import Webcam

    todo = plan(ROOT / "tools" / "eval" / "data")
    if not todo:
        print("All clips already exist in tools/eval/data/.")
        return 0
    with Webcam() as cam:
        for n, (label, text, path) in enumerate(todo, 1):
            # wait for SPACE
            while True:
                frame = cam.read()
                if frame is None:
                    continue
                put_text(frame, f"Clip {n}/{len(todo)}  [{label}]", 30, (0, 220, 255))
                put_text(frame, text, 62)
                put_text(frame, "SPACE: record     Q: quit", frame.shape[0] - 16, scale=0.6)
                cv2.imshow("Record clips", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    return 0
                if key == ord(" "):
                    break
            record(cam, path, text)
    cv2.destroyAllWindows()
    print("Done. Now run: python tools/eval/evaluate_gestures.py")
    return 0


def record(cam, path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    while time.time() - start < COUNTDOWN:
        frame = cam.read()
        if frame is None:
            continue
        put_text(frame, str(COUNTDOWN - int(time.time() - start)), 80, (0, 220, 255), 2.5)
        put_text(frame, text, 30)
        cv2.imshow("Record clips", frame)
        cv2.waitKey(1)
    writer = None
    start = time.time()
    while time.time() - start < SECONDS:
        frame = cam.read()
        if frame is None:
            continue
        if writer is None:
            h, w = frame.shape[:2]
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (w, h))
        # the clip is saved unmirrored; the evaluation mirrors it like the game does
        writer.write(cv2.flip(frame, 1))
        shown = frame.copy()
        put_text(shown, f"REC {SECONDS - int(time.time() - start)} s", 30, (60, 60, 255))
        cv2.imshow("Record clips", shown)
        cv2.waitKey(1)
    if writer:
        writer.release()


if __name__ == "__main__":
    sys.exit(main())
