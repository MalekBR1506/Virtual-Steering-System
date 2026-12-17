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
    from virtual_steering.tracking import cameras

    monkeypatch.setattr(cameras, "opens", lambda index, backend=None: False)
    monkeypatch.setattr(cameras, "device_names", lambda: [])


class IdleController:
    """Stands in for the shared camera in tests: it never opens a real webcam."""

    error = None
    camera_index = 0

    def __init__(self):
        from virtual_steering.steering.controls import Controls

        self.controls = Controls()
        self.tracking = True
        self.large_preview = False
        self.preview_width = 320
        self.stopped = False

    def get(self):
        return self.controls, None

    def get_hands(self):
        return None

    def get_framing(self):
        from virtual_steering.tracking import framing

        return framing.Framing(framing.NO_HANDS)

    def set_calibration(self, calibration):
        pass

    def stats(self):
        from virtual_steering.tracking.pipeline import Stats

        return Stats()

    def wait_opened(self, timeout=5.0):
        return True

    def stop(self):
        self.stopped = True


@pytest.fixture(autouse=True)
def no_real_camera_in_the_app(monkeypatch):
    """The app opens its shared camera at startup: tests give it one that is only a stand-in."""
    from virtual_steering.game import app as app_module

    monkeypatch.setattr(app_module, "start_hand_controller", IdleController)
