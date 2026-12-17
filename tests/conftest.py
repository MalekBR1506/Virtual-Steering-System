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


class _BlankCamera:
    """What the settings preview opens in tests instead of a real webcam."""

    def read(self):
        import numpy as np
        return np.zeros((240, 320, 3), np.uint8)

    def release(self):
        pass


@pytest.fixture(autouse=True)
def no_real_preview_camera(monkeypatch):
    from tracking import cameras
    monkeypatch.setattr(cameras, "_open_for_preview", lambda index: _BlankCamera())
