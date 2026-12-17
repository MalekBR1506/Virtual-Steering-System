"""Download helper for the MediaPipe hand landmarker model."""

from __future__ import annotations

import urllib.request
from pathlib import Path

from virtual_steering.paths import model_path

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)


def ensure_model(path: Path | str | None = None) -> Path:
    """Return the model path, downloading the file on first use."""
    path = Path(path) if path else model_path()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading hand landmarker model to {path} ...")
        urllib.request.urlretrieve(MODEL_URL, path)
    return path
