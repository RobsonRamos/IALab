import shutil

import pytest
from fastapi.testclient import TestClient

from agent import main
from backend.main import app
from backend.seed import seed


@pytest.fixture(scope="session")
def seeded(tmp_path_factory):
    path = tmp_path_factory.mktemp("seeded") / "seeded.db"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("UNDERCOVER_DB", str(path))
        seed()
    return path


@pytest.fixture(autouse=True)
def database(seeded, tmp_path, monkeypatch):
    path = shutil.copy(seeded, tmp_path / "test.db")
    monkeypatch.setenv("UNDERCOVER_DB", str(path))


@pytest.fixture(autouse=True)
def api(monkeypatch):
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(main, "RETRY_DELAY", 0)
