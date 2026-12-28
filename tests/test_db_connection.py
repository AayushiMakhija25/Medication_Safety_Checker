import sqlite3

from src.database.db_connection import get_connection, initialize_database


def test_older_database_is_migrated_before_indexes(tmp_path):
    database_path = tmp_path / "legacy.db"
    legacy = sqlite3.connect(database_path)
    legacy.execute(
        "CREATE TABLE interaction_rules (rule_id INTEGER PRIMARY KEY, "
        "ingredient_a_id INTEGER, ingredient_b_id INTEGER)"
    )
    legacy.close()

    assert "interaction_rules" in initialize_database(database_path)

    connection = get_connection(database_path)
    columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(interaction_rules)")
    }
    indexes = {
        row["name"] for row in connection.execute("PRAGMA index_list(interaction_rules)")
    }
    connection.close()

    assert "active" in columns
    assert "idx_interaction_rules_pair_active" in indexes
