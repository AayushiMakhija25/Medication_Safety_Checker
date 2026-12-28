"""Persistence for staged interaction rules."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.import_staging import (
    REVIEW_ACTIVATED,
    REVIEW_REVIEWED,
    InteractionStagingRecord,
)


class InteractionStagingRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def insert(self, record: InteractionStagingRecord) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO interaction_import_staging (
                ingredient_a_name, ingredient_b_name, ingredient_a_id, ingredient_b_id,
                relation, description, severity_if_sourced, source_name, source_url,
                source_record_id, version, validation_status, validation_message,
                review_status, activated_rule_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.ingredient_a_name,
                record.ingredient_b_name,
                record.ingredient_a_id,
                record.ingredient_b_id,
                record.relation,
                record.description,
                record.severity_if_sourced,
                record.source_name,
                record.source_url,
                record.source_record_id,
                record.version,
                record.validation_status,
                record.validation_message,
                record.review_status,
                record.activated_rule_id,
            ),
        )
        return cursor.lastrowid

    def find_by_id(
        self, staging_id: int
    ) -> Optional[InteractionStagingRecord]:
        row = self.connection.execute(
            "SELECT * FROM interaction_import_staging WHERE staging_id = ?",
            (staging_id,),
        ).fetchone()
        return _row_to_record(row)

    def list_all(self) -> list[InteractionStagingRecord]:
        rows = self.connection.execute(
            "SELECT * FROM interaction_import_staging ORDER BY staging_id"
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def update_validation(self, record: InteractionStagingRecord) -> None:
        self.connection.execute(
            """
            UPDATE interaction_import_staging
            SET ingredient_a_id = ?, ingredient_b_id = ?,
                validation_status = ?, validation_message = ?
            WHERE staging_id = ?
            """,
            (
                record.ingredient_a_id,
                record.ingredient_b_id,
                record.validation_status,
                record.validation_message,
                record.staging_id,
            ),
        )

    def mark_reviewed(self, staging_id: int) -> None:
        self.connection.execute(
            """
            UPDATE interaction_import_staging
            SET review_status = ?
            WHERE staging_id = ?
            """,
            (REVIEW_REVIEWED, staging_id),
        )

    def mark_activated(self, staging_id: int, rule_id: int) -> None:
        self.connection.execute(
            """
            UPDATE interaction_import_staging
            SET review_status = ?, activated_rule_id = ?
            WHERE staging_id = ?
            """,
            (REVIEW_ACTIVATED, rule_id, staging_id),
        )


def _row_to_record(
    row: sqlite3.Row | None,
) -> Optional[InteractionStagingRecord]:
    if row is None:
        return None
    return InteractionStagingRecord(
        staging_id=row["staging_id"],
        ingredient_a_name=row["ingredient_a_name"],
        ingredient_b_name=row["ingredient_b_name"],
        ingredient_a_id=row["ingredient_a_id"],
        ingredient_b_id=row["ingredient_b_id"],
        relation=row["relation"],
        description=row["description"],
        severity_if_sourced=row["severity_if_sourced"],
        source_name=row["source_name"],
        source_url=row["source_url"],
        source_record_id=row["source_record_id"],
        version=row["version"],
        validation_status=row["validation_status"],
        validation_message=row["validation_message"],
        review_status=row["review_status"],
        activated_rule_id=row["activated_rule_id"],
    )
