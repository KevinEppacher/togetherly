import json
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError


def test_server_commands_disable_access_logs() -> None:
    root = Path(__file__).resolve().parents[2]
    development = "uv run uvicorn togetherly.main:app --reload --no-access-log"
    assert development in (root / "README.md").read_text().splitlines()
    dockerfile = (root / "docker/Dockerfile").read_text()
    command = json.loads(dockerfile.split("CMD ")[-1])[-1]
    assert "exec uvicorn togetherly.main:app " in command
    assert "--no-access-log" in command.split()


def test_statement_parameters_are_hidden(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    marker = "synthetic-private-parameter"
    caplog.set_level("INFO", logger="sqlalchemy.engine")
    with engine.connect() as connection, pytest.raises(SQLAlchemyError) as failure:
        connection.execute(text("SELECT missing_function(:value)"), {"value": marker})
    assert marker not in str(failure.value)
    assert "missing_function" in caplog.text
    assert marker not in caplog.text
