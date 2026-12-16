import pytest


@pytest.fixture(autouse=True)
def isolated_save_dir(tmp_path, monkeypatch):
    """Never touch the real best-score file during tests."""
    monkeypatch.setenv("VSS_SAVE_DIR", str(tmp_path / "save"))
