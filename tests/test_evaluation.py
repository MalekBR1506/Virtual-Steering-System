import importlib.util
from pathlib import Path

import numpy as np
import pytest

from virtual_steering.tracking.hand_tracker import Hands

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / "eval" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ev = load("evaluate_gestures")
rec = load("record_clips")

TIPS, PIPS = (8, 12, 16, 20), (6, 10, 14, 18)


def make_hand(extended, x=0.0):
    hand = [(x, 0.5)] * 21
    for i, (tip, pip) in enumerate(zip(TIPS, PIPS)):
        hand[pip] = (x + 0.02 * (i + 1), 0.4)
        hand[tip] = (x + 0.02 * (i + 1), 0.2 if i < extended else 0.45)
    return hand


def hands(left, right):
    a = None if left is None else make_hand(left, 0.2)
    b = None if right is None else make_hand(right, 0.7)
    return Hands(left=a, right=b)


FISTS, OPEN = hands(0, 0), hands(4, 4)


def test_predictions_follow_the_game_logic():
    frames = [FISTS] * 20 + [OPEN] * 20 + [hands(2, 2)] * 20 + [Hands()] * 20
    labels = ev.predict_sequence(frames)
    assert labels[19] == "drive" and labels[39] == "brake"
    assert labels[59] == "hold" and labels[79] == "none"


def test_confusion_matrix_and_accuracy():
    truth = ["drive", "drive", "brake", "none"]
    predicted = ["drive", "brake", "brake", "none"]
    m = ev.confusion_matrix(truth, predicted)
    assert m.shape == (4, 4) and m.sum() == 4
    assert m[0, 0] == 1 and m[0, 1] == 1 and m[1, 1] == 1 and m[3, 3] == 1
    assert ev.accuracy(m) == pytest.approx(0.75)
    assert ev.accuracy(np.zeros((4, 4), dtype=int)) == 0.0


def test_precision_and_recall():
    m = ev.confusion_matrix(["drive"] * 4 + ["brake"] * 2,
                            ["drive", "drive", "drive", "brake", "drive", "brake"])
    (p_drive, r_drive), (p_brake, r_brake) = ev.per_class(m)[:2]
    assert r_drive == pytest.approx(3 / 4) and p_drive == pytest.approx(3 / 4)
    assert r_brake == pytest.approx(0.5) and p_brake == pytest.approx(0.5)
    assert ev.per_class(m)[3] == (0.0, 0.0)          # a class without any frames


def test_markdown_table_lists_every_gesture_and_the_overall_accuracy():
    m = ev.confusion_matrix(["drive", "brake"], ["drive", "brake"])
    table = ev.markdown_table(m, clips=2)
    for label in ev.LABELS:
        assert f"| {label} |" in table
    assert "100.0%" in table and "2 clips" in table


def test_confusion_matrix_png_is_written(tmp_path):
    m = ev.confusion_matrix(["drive", "brake", "hold", "none"], ["drive", "drive", "hold", "none"])
    out = tmp_path / "sub" / "cm.png"
    ev.save_confusion_png(m, out)
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_clips_are_found_by_folder(tmp_path):
    for name in ("drive/a.mp4", "drive/b.AVI", "brake/c.mov", "hold/notes.txt", "other/x.mp4"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    found = [(label, p.name) for label, p in ev.find_clips(tmp_path)]
    assert found == [("drive", "a.mp4"), ("drive", "b.AVI"), ("brake", "c.mov")]


def test_evaluate_whole_clips_with_a_fake_tracker(tmp_path, monkeypatch):
    import cv2
    clips = []
    for label in ("drive", "brake"):
        path = tmp_path / f"{label}.mp4"
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (64, 48))
        for _ in range(40):
            writer.write(np.zeros((48, 64, 3), np.uint8))
        writer.release()
        clips.append((label, path))

    class FakeTracker:
        def __init__(self, hands):
            self.hands = hands

        def detect(self, frame, timestamp_ms):
            return self.hands

        def close(self):
            pass

    made = iter([FISTS, OPEN])
    logs = []
    truth, predicted = ev.evaluate(clips, lambda: FakeTracker(next(made)), skip_seconds=1.0,
                                   log=logs.append)
    # 40 frames at 10 fps, the first second (10 frames) is skipped
    assert truth.count("drive") == 30 and truth.count("brake") == 30
    assert ev.accuracy(ev.confusion_matrix(truth, predicted)) > 0.9
    assert len(logs) == 2


def test_main_without_clips_explains_what_to_do(tmp_path, capsys):
    assert ev.main(["--data", str(tmp_path)]) == 1
    assert "tools/eval/README.md" in capsys.readouterr().out


def test_recording_plan_skips_existing_clips(tmp_path):
    todo = rec.plan(tmp_path)
    assert len(todo) == 12 and {label for label, _, _ in todo} == set(ev.LABELS)
    todo[0][2].parent.mkdir(parents=True)
    todo[0][2].write_bytes(b"x")
    assert len(rec.plan(tmp_path)) == 11
