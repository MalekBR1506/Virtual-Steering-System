"""Where bundled files (sounds, the model) live, also inside the packaged .exe."""
import sys
from pathlib import Path


def resource_path(*parts):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base.joinpath(*parts)
