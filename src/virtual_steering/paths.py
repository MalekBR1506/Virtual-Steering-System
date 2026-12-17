"""Where files live: bundled resources, the saved settings and the downloaded model."""

from __future__ import annotations

import os
import sys
from pathlib import Path

MODEL_FILE = "hand_landmarker.task"


def package_dir() -> Path:
    """The folder of this package, also inside the packaged .exe."""
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        return Path(bundled) / "virtual_steering"
    return Path(__file__).resolve().parent


def resource_path(*parts: str) -> Path:
    """A file shipped with the package (sounds, ...)."""
    return package_dir().joinpath(*parts)


def data_dir() -> Path:
    """The player's data folder. VSS_SAVE_DIR overrides the default (used by tests)."""
    folder = os.environ.get("VSS_SAVE_DIR")
    return Path(folder) if folder else Path.home() / ".virtual-steering-system"


def model_path() -> Path:
    """Where the hand landmarker model is: bundled in the .exe, else in the data folder."""
    if getattr(sys, "_MEIPASS", None):
        return resource_path("models", MODEL_FILE)
    return data_dir() / "models" / MODEL_FILE
