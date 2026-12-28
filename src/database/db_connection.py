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


def list_tables(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    return [row["name"] for row in rows]


def initialize_database(database_path: Path | str = DATABASE_PATH) -> list[str]:
    connection = get_connection(database_path)
    try:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema_sql)
        _ensure_patient_columns(connection)
        _ensure_interaction_rule_active_column(connection)
        _ensure_dosage_rule_review_date_column(connection)
        _ensure_dataset_source_provenance_columns(connection)
        _ensure_indexes(connection)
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


def _ensure_indexes(connection: sqlite3.Connection) -> None:
    statements = (
        "CREATE INDEX IF NOT EXISTS idx_patients_user_id ON patients(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_medications_product_name ON medications(product_name)",
        "CREATE INDEX IF NOT EXISTS idx_medications_ingredient_id ON medications(ingredient_id)",
        """
        CREATE INDEX IF NOT EXISTS idx_patient_medications_patient_status
        ON patient_medications(patient_id, status)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_interaction_rules_pair_active
        ON interaction_rules(ingredient_a_id, ingredient_b_id, active)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_dosage_rules_ingredient_active
        ON dosage_rules(ingredient_id, active)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_analysis_history_patient_time
        ON analysis_history(patient_id, analyzed_at)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_safety_alerts_analysis_category
        ON safety_alerts(analysis_id, category)
        """,
        "CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at)",
    )
    for statement in statements:
        connection.execute(statement)
