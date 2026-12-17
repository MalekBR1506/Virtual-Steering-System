"""The packages depend on each other in one direction only.

tracking, steering     know nothing about the others
gamepad                may use steering
runtime                wires tracking and steering together
game                   may use everything below it
"""

import ast
from pathlib import Path

import virtual_steering

ROOT = Path(virtual_steering.__file__).parent
ALLOWED = {
    "tracking": set(),
    "steering": set(),
    "gamepad": {"steering"},
    "runtime": {"tracking", "steering"},
    "game": {"tracking", "steering", "gamepad", "runtime"},
}


def imported_packages(path):
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names = []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        elif isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        for name in names:
            parts = name.split(".")
            if parts[0] == "virtual_steering" and len(parts) > 1:
                found.add(parts[1])
    return found


def test_packages_only_import_downwards():
    problems = []
    for package, allowed in ALLOWED.items():
        for path in (ROOT / package).rglob("*.py"):
            extra = imported_packages(path) - allowed - {package, "paths", "datatypes"}
            if extra:
                problems.append(f"{path.relative_to(ROOT)} imports {sorted(extra)}")
    assert not problems, "\n".join(problems)


def test_app_is_split_into_small_modules():
    sizes = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in (ROOT / "game").glob("*.py")
    }
    assert sizes["app.py"] < 600
    for name in ("states.py", "audio.py", "player_input.py", "overlays.py", "camera_control.py"):
        assert sizes[name] < 150
