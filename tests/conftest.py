import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_save_dir(tmp_path, monkeypatch):
    """Never touch the real best-score file during tests."""
    monkeypatch.setenv("VSS_SAVE_DIR", str(tmp_path / "save"))


@pytest.fixture(autouse=True)
def no_real_cameras(monkeypatch):
    """Tests never probe real cameras: by default the PC has none."""
    from tracking import cameras
    monkeypatch.setattr(cameras, "opens", lambda index, backend=None: False)
    monkeypatch.setattr(cameras, "device_names", lambda: [])
