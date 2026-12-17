"""Settings saved on this computer: best score, calibration, sound."""
import json
import os
from pathlib import Path


def save_path():
    """Where the save file lives. VSS_SAVE_DIR overrides the default (used by tests)."""
    folder = os.environ.get("VSS_SAVE_DIR")
    base = Path(folder) if folder else Path.home() / ".virtual-steering-system"
    return base / "save.json"


def load_data(path=None):
    """Return everything saved, or an empty dict if there is nothing or it is unreadable."""
    path = Path(path) if path else save_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def update_data(path=None, **values):
    """Merge values into the save file. Failing to save must never crash the game."""
    path = Path(path) if path else save_path()
    data = load_data(path)
    data.update(values)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def load_best(path=None):
    """Return the saved best score, or 0 if there is none or the file is unreadable."""
    try:
        return max(0, int(load_data(path).get("best", 0)))
    except (ValueError, TypeError):
        return 0


def save_best(best, path=None):
    update_data(path, best=int(best))


def load_calibration(path=None):
    """Return the saved Calibration, or None."""
    from steering.calibration import Calibration
    return Calibration.from_dict(load_data(path).get("calibration"))


def save_calibration(calibration, path=None):
    update_data(path, calibration=calibration.to_dict())


def load_muted(path=None):
    return bool(load_data(path).get("muted", False))


def save_muted(muted, path=None):
    update_data(path, muted=bool(muted))


def load_camera(path=None):
    """Return (camera index, resolution text); resolution is "auto" or e.g. "1280x720"."""
    data = load_data(path)
    try:
        index = max(0, int(data.get("camera_index", 0)))
    except (ValueError, TypeError):
        index = 0
    resolution = data.get("resolution", "auto")
    return index, resolution if isinstance(resolution, str) else "auto"


def load_camera_name(path=None):
    """The device name of the saved camera ("" if unknown)."""
    name = load_data(path).get("camera_name", "")
    return name if isinstance(name, str) else ""


def save_camera(index, resolution, path=None, name=""):
    update_data(path, camera_index=int(index), resolution=str(resolution),
                camera_name=str(name))


def load_volume(path=None, default=0.7):
    """The saved master volume (0..1)."""
    try:
        return min(1.0, max(0.0, float(load_data(path).get("volume", default))))
    except (ValueError, TypeError):
        return default


def save_volume(volume, path=None):
    update_data(path, volume=round(float(volume), 2))


def load_performance(path=None):
    """The saved performance level name, or "" if the player never chose one."""
    name = load_data(path).get("performance", "")
    return name if isinstance(name, str) else ""


def save_performance(name, path=None):
    update_data(path, performance=str(name))


def load_difficulty(path=None):
    """The saved difficulty name ("Normal" if there is none)."""
    name = load_data(path).get("difficulty", "Normal")
    return name if isinstance(name, str) else "Normal"


def save_difficulty(name, path=None):
    update_data(path, difficulty=str(name))
