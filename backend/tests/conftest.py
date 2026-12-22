from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from togetherly.persistence.database import open_engine


@pytest.fixture(autouse=True)
def isolate_database(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "local.sqlite3"))


@pytest.fixture
def config(tmp_path, monkeypatch):
    path = tmp_path / "nested" / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(path))
    cfg = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    cfg.attributes["database_path"] = path
    return cfg


@pytest.fixture
def engine(config):
    command.upgrade(config, "head")
    db = open_engine()
    try:
        yield db
    finally:
        db.dispose()
