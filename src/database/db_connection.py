import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = BASE_DIR / "medication_safety.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"
INDEX_MARKER = "CREATE INDEX"

MIGRATED_COLUMNS = {
    "patients": {
        "user_id": "INTEGER",
        "age": "INTEGER",
        "sex": "TEXT",
    },
    "interaction_rules": {"active": "INTEGER NOT NULL DEFAULT 0"},
    "dosage_rules": {"review_date": "TEXT"},
    "dataset_sources": {
        "dataset_version": "TEXT",
        "retrieved_at": "TEXT",
    },
}


def get_connection(database_path: Path | str = DATABASE_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def list_tables(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    return [row["name"] for row in rows]


def initialize_database(database_path: Path | str = DATABASE_PATH) -> list[str]:
    connection = get_connection(database_path)
    try:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        tables_sql, index_marker, indexes_sql = schema_sql.partition(INDEX_MARKER)
        connection.executescript(tables_sql)
        for table, columns in MIGRATED_COLUMNS.items():
            _add_missing_columns(connection, table, columns)
        connection.executescript(index_marker + indexes_sql)
        connection.commit()
        return list_tables(connection)
    finally:
        connection.close()


def _add_missing_columns(
    connection: sqlite3.Connection, table: str, columns: dict[str, str]
) -> None:
    existing = {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
    }
    for name, definition in columns.items():
        if name not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
