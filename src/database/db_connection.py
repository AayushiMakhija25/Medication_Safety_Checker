import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = BASE_DIR / "medication_safety.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"


def get_connection(database_path: Path | str = DATABASE_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def list_tables(connection: sqlite3.Connection | None = None) -> list[str]:
    owns_connection = connection is None
    connection = connection or get_connection()
    try:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        return [row["name"] for row in rows]
    finally:
        if owns_connection:
            connection.close()


def initialize_database(database_path: Path | str = DATABASE_PATH) -> list[str]:
    connection = get_connection(database_path)
    try:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema_sql)
        _ensure_patient_columns(connection)
        connection.commit()
        return list_tables(connection)
    finally:
        connection.close()


def _ensure_patient_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(patients)").fetchall()
    }
    if "user_id" not in columns:
        connection.execute("ALTER TABLE patients ADD COLUMN user_id INTEGER")
    if "age" not in columns:
        connection.execute("ALTER TABLE patients ADD COLUMN age INTEGER")
    if "sex" not in columns:
        connection.execute("ALTER TABLE patients ADD COLUMN sex TEXT")
