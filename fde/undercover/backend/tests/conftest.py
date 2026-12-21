import shutil

import pytest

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
