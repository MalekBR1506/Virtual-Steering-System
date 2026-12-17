"""Settings saved on this computer: best score, calibration, sound."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from virtual_steering.paths import data_dir

if TYPE_CHECKING:
    from typing import Any

    from virtual_steering.steering.calibration import Calibration


def save_path() -> Path:
    """Where the save file lives."""
    return data_dir() / "save.json"


def load_data(path: Path | str | None = None) -> dict[str, Any]:
    """Return everything saved, or an empty dict if there is nothing or it is unreadable."""
    path = Path(path) if path else save_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def update_data(path: Path | str | None = None, **values: Any) -> None:
    """Merge values into the save file. Failing to save must never crash the game."""
    path = Path(path) if path else save_path()
    data = load_data(path)
    data.update(values)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def load_best(path: Path | str | None = None) -> int:
    """Return the saved best score, or 0 if there is none or the file is unreadable."""
    try:
        return max(0, int(load_data(path).get("best", 0)))
    except (ValueError, TypeError):
        return 0


def save_best(best: int, path: Path | str | None = None) -> None:
    """Save the best score."""
    update_data(path, best=int(best))


def load_calibration(path: Path | str | None = None) -> Calibration | None:
    """Return the saved Calibration, or None."""
    from virtual_steering.steering.calibration import Calibration

    saved = load_data(path).get("calibration")
    return Calibration.from_dict(saved) if isinstance(saved, dict) else None


def save_calibration(calibration: Calibration, path: Path | str | None = None) -> None:
    """Save the calibration."""
    update_data(path, calibration=calibration.to_dict())


def load_muted(path: Path | str | None = None) -> bool:
    """Whether the sound was left off."""
    return bool(load_data(path).get("muted", False))


def save_muted(muted: bool, path: Path | str | None = None) -> None:
    """Save whether the sound is off."""
    update_data(path, muted=bool(muted))


def load_camera(path: Path | str | None = None) -> tuple[int, str]:
    """Return (camera index, resolution text); resolution is "auto" or e.g. "1280x720"."""
    data = load_data(path)
    try:
        index = max(0, int(data.get("camera_index", 0)))
    except (ValueError, TypeError):
        index = 0
    resolution = data.get("resolution", "auto")
    return index, resolution if isinstance(resolution, str) else "auto"


def load_camera_name(path: Path | str | None = None) -> str:
    """The device name of the saved camera ("" if unknown)."""
    name = load_data(path).get("camera_name", "")
    return name if isinstance(name, str) else ""


def save_camera(
    index: int,
    resolution: str | tuple[int, int] | None,
    path: Path | str | None = None,
    name: str = "",
) -> None:
    """Save the camera index, resolution and device name."""
    update_data(path, camera_index=int(index), resolution=str(resolution), camera_name=str(name))


def load_volume(path: Path | str | None = None, default: float = 0.7) -> float:
    """The saved master volume (0..1)."""
    try:
        return min(1.0, max(0.0, float(load_data(path).get("volume", default))))
    except (ValueError, TypeError):
        return default


def save_volume(volume: float, path: Path | str | None = None) -> None:
    """Save the master volume (0..1)."""
    update_data(path, volume=round(float(volume), 2))


def load_performance(path: Path | str | None = None) -> str:
    """The saved performance level name, or "" if the player never chose one."""
    name = load_data(path).get("performance", "")
    return name if isinstance(name, str) else ""


def save_performance(name: str, path: Path | str | None = None) -> None:
    """Save the performance level name."""
    update_data(path, performance=str(name))


def load_difficulty(path: Path | str | None = None) -> str:
    """The saved difficulty name ("Normal" if there is none)."""
    name = load_data(path).get("difficulty", "Normal")
    return name if isinstance(name, str) else "Normal"


def save_difficulty(name: str, path: Path | str | None = None) -> None:
    """Save the difficulty name."""
    update_data(path, difficulty=str(name))
