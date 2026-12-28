import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = BASE_DIR / "medication_safety.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"
INDEX_MARKER = "CREATE INDEX"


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
        _ensure_patient_columns(connection)
        _ensure_interaction_rule_active_column(connection)
        _ensure_dosage_rule_review_date_column(connection)
        _ensure_dataset_source_provenance_columns(connection)
        connection.executescript(index_marker + indexes_sql)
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


def _ensure_interaction_rule_active_column(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(interaction_rules)").fetchall()
    }
    if "active" not in columns:
        connection.execute(
            "ALTER TABLE interaction_rules ADD COLUMN active INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_dosage_rule_review_date_column(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(dosage_rules)").fetchall()
    }
    if "review_date" not in columns:
        connection.execute("ALTER TABLE dosage_rules ADD COLUMN review_date TEXT")


def _ensure_dataset_source_provenance_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(dataset_sources)").fetchall()
    }
    if "dataset_version" not in columns:
        connection.execute("ALTER TABLE dataset_sources ADD COLUMN dataset_version TEXT")
    if "retrieved_at" not in columns:
        connection.execute("ALTER TABLE dataset_sources ADD COLUMN retrieved_at TEXT")
