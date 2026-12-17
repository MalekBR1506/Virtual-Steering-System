"""Evaluate the gesture classifier on recorded clips.

Put clips in tools/eval/data/<label>/ (see tools/eval/README.md for what to film), then run:

    python tools/eval/evaluate_gestures.py

Every frame of every clip is run through the same hand tracker and control logic
the game uses. The label is the name of the folder the clip is in. The script
prints the accuracy, and writes a confusion matrix (PNG) and a results table
(Markdown) to docs/evaluation/.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from virtual_steering.steering.controls import ControlMapper

ROOT = Path(__file__).resolve().parents[2]

# Folder name -> what the game shows for it.
LABELS = ["drive", "brake", "hold", "none"]
GAME_LABEL = {"DRIVE": "drive", "BRAKE": "brake", "HOLD": "hold", "NO HANDS": "none"}
VIDEO_TYPES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
SKIP_SECONDS = 1.0  # the first second of a clip is spent getting the hands in place


def find_clips(data_dir):
    """Return [(label, path)] for every clip in data_dir/<label>/."""
    clips = []
    for label in LABELS:
        folder = Path(data_dir) / label
        if folder.is_dir():
            clips += [
                (label, p) for p in sorted(folder.iterdir()) if p.suffix.lower() in VIDEO_TYPES
            ]
    return clips


def predict_sequence(hands_per_frame, mapper=None):
    """Run the game's control logic over a sequence of Hands; one label per frame."""
    mapper = mapper or ControlMapper()
    return [GAME_LABEL[mapper.update(hands).gesture] for hands in hands_per_frame]


def confusion_matrix(truth, predicted, labels=LABELS):
    """Matrix m[i][j] = frames of true class i that were predicted as class j."""
    index = {label: i for i, label in enumerate(labels)}
    matrix = np.zeros((len(labels), len(labels)), dtype=int)
    for t, p in zip(truth, predicted):
        matrix[index[t], index[p]] += 1
    return matrix


def accuracy(matrix):
    total = matrix.sum()
    return float(np.trace(matrix) / total) if total else 0.0


def per_class(matrix):
    """Precision and recall for every class (0 when there is nothing to divide by)."""
    rows = []
    for i in range(len(matrix)):
        tp = matrix[i, i]
        recall = tp / matrix[i].sum() if matrix[i].sum() else 0.0
        precision = tp / matrix[:, i].sum() if matrix[:, i].sum() else 0.0
        rows.append((float(precision), float(recall)))
    return rows


def markdown_table(matrix, labels=LABELS, clips=None):
    """The results as a Markdown table, ready to paste into the README."""
    lines = ["| Gesture | Frames | Precision | Recall |", "|---|---:|---:|---:|"]
    for label, row, (precision, recall) in zip(labels, matrix, per_class(matrix)):
        lines.append(f"| {label} | {int(row.sum())} | {precision:.1%} | {recall:.1%} |")
    overall = f"| **Overall accuracy** | **{int(matrix.sum())}** | | **{accuracy(matrix):.1%}** |"
    lines.append(overall)
    if clips is not None:
        lines.append("")
        lines.append(f"{clips} clips, every frame after the first second counted.")
    return "\n".join(lines)


def save_confusion_png(matrix, path, labels=LABELS):
    """Draw the confusion matrix with counts and row percentages."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    shares = matrix / np.maximum(matrix.sum(axis=1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(6, 5), dpi=150)
    image = ax.imshow(shares, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title(f"Gesture confusion matrix (accuracy {accuracy(matrix):.1%})")
    for i in range(len(labels)):
        for j in range(len(labels)):
            color = "white" if shares[i, j] > 0.5 else "black"
            ax.text(
                j,
                i,
                f"{matrix[i, j]}\n{shares[i, j]:.0%}",
                ha="center",
                va="center",
                color=color,
                fontsize=9,
            )
    fig.colorbar(image, ax=ax, fraction=0.046, label="Share of the actual class")
    fig.tight_layout()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def clip_hands(path, tracker, skip_seconds=SKIP_SECONDS):
    """Yield the detected Hands of every frame of a clip, after the settling time."""
    import cv2

    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    index = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)  # the game mirrors the camera too
            hands = tracker.detect(frame, index / fps * 1000)
            index += 1
            yield index > skip_seconds * fps, hands
    finally:
        cap.release()


def evaluate(clips, tracker_factory, skip_seconds=SKIP_SECONDS, log=print):
    """Return (true labels, predicted labels) over all counted frames."""
    truth, predicted = [], []
    for label, path in clips:
        tracker = tracker_factory()  # a fresh tracker per clip: no state leaks between clips
        try:
            frames = list(clip_hands(path, tracker, skip_seconds))
        finally:
            tracker.close()
        labels = predict_sequence([hands for _, hands in frames])
        counted = [p for (keep, _), p in zip(frames, labels) if keep]
        truth += [label] * len(counted)
        predicted += counted
        right = sum(1 for p in counted if p == label)
        log(f"  {label:6s} {path.name:30s} {right}/{len(counted)} frames correct")
    return truth, predicted


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", default=str(ROOT / "tools" / "eval" / "data"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "evaluation"))
    parser.add_argument("--skip-seconds", type=float, default=SKIP_SECONDS)
    args = parser.parse_args(argv)

    clips = find_clips(args.data)
    if not clips:
        print(f"No clips found in {args.data}/<{'|'.join(LABELS)}>/. See tools/eval/README.md.")
        return 1
    from virtual_steering.tracking.hand_tracker import HandTracker

    print(f"Evaluating {len(clips)} clips...")
    began = time.time()
    truth, predicted = evaluate(clips, HandTracker, args.skip_seconds)
    matrix = confusion_matrix(truth, predicted)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    save_confusion_png(matrix, out / "confusion_matrix.png")
    table = markdown_table(matrix, clips=len(clips))
    (out / "results.md").write_text(table + "\n", encoding="utf-8")
    (out / "results.json").write_text(
        json.dumps(
            {
                "labels": LABELS,
                "matrix": matrix.tolist(),
                "accuracy": accuracy(matrix),
                "clips": len(clips),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print()
    print(table)
    print(
        f"\nWrote {out / 'confusion_matrix.png'} and {out / 'results.md'} "
        f"({time.time() - began:.0f} s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
