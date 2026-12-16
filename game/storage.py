"""Best score saved on this computer."""
import json
import os
from pathlib import Path


def save_path():
    """Where the save file lives. VSS_SAVE_DIR overrides the default (used by tests)."""
    folder = os.environ.get("VSS_SAVE_DIR")
    base = Path(folder) if folder else Path.home() / ".virtual-steering-system"
    return base / "save.json"


def load_best(path=None):
    """Return the saved best score, or 0 if there is none or the file is unreadable."""
    path = Path(path) if path else save_path()
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("best", 0)
        return max(0, int(value))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def save_best(best, path=None):
    """Write the best score. Failing to save must never crash the game."""
    path = Path(path) if path else save_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"best": int(best)}), encoding="utf-8")
    except OSError:
        pass
