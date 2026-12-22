import sqlite3
from pathlib import Path

import pytest

from src.database.db_connection import SCHEMA_PATH, get_connection


@pytest.fixture()
def connection(tmp_path: Path) -> sqlite3.Connection:
    db_path = tmp_path / "test_medication_safety.db"
    connection = get_connection(db_path)
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    yield connection
    connection.close()
