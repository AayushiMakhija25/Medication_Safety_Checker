"""Persistence for staged imports, mapping review, and rule activation."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.import_staging import (
    ActivatedRuleSummary,
    InteractionStagingRecord,
    MedicationStagingRecord,
)


class ImportRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def insert_medication_staging(self, record: MedicationStagingRecord) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO medication_import_staging (
                product_name, generic_name, ingredient_name, rxcui, source_name,
                source_record_id, dataset_version, mapping_status,
                validation_message, candidate_ingredients
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.product_name,
                record.generic_name,
                record.ingredient_name,
                record.rxcui,
                record.source_name,
                record.source_record_id,
                record.dataset_version,
                record.mapping_status,
                record.validation_message,
                record.candidate_ingredients,
            ),
        )
        return cursor.lastrowid

    def find_medication_staging(
        self, staging_id: int
    ) -> Optional[MedicationStagingRecord]:
        row = self.connection.execute(
            "SELECT * FROM medication_import_staging WHERE staging_id = ?",
            (staging_id,),
        ).fetchone()
        return _row_to_medication_staging(row)

    def list_medication_staging(
        self, mapping_status: Optional[str] = None
    ) -> list[MedicationStagingRecord]:
        if mapping_status is None:
            rows = self.connection.execute(
                "SELECT * FROM medication_import_staging ORDER BY staging_id"
            ).fetchall()
        else:
            rows = self.connection.execute(
                """
                SELECT * FROM medication_import_staging
                WHERE mapping_status = ?
                ORDER BY staging_id
                """,
                (mapping_status,),
            ).fetchall()
        return [_row_to_medication_staging(row) for row in rows]

    def list_unresolved_medication_staging(self) -> list[MedicationStagingRecord]:
        records = []
        for status in ("unresolved", "ambiguous"):
            records.extend(self.list_medication_staging(status))
        return records

    def update_medication_mapping(self, record: MedicationStagingRecord) -> None:
        self.connection.execute(
            """
            UPDATE medication_import_staging
            SET ingredient_name = ?, rxcui = ?, mapping_status = ?,
                validation_message = ?
            WHERE staging_id = ?
            """,
            (
                record.ingredient_name,
                record.rxcui,
                record.mapping_status,
                record.validation_message,
                record.staging_id,
            ),
        )

    def insert_interaction_staging(self, record: InteractionStagingRecord) -> int:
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

    def find_interaction_staging(
        self, staging_id: int
    ) -> Optional[InteractionStagingRecord]:
        row = self.connection.execute(
            "SELECT * FROM interaction_import_staging WHERE staging_id = ?",
            (staging_id,),
        ).fetchone()
        return _row_to_interaction_staging(row)

    def list_interaction_staging(self) -> list[InteractionStagingRecord]:
        rows = self.connection.execute(
            "SELECT * FROM interaction_import_staging ORDER BY staging_id"
        ).fetchall()
        return [_row_to_interaction_staging(row) for row in rows]

    def update_interaction_validation(self, record: InteractionStagingRecord) -> None:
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

    def mark_interaction_reviewed(self, staging_id: int) -> None:
        self.connection.execute(
            """
            UPDATE interaction_import_staging
            SET review_status = 'reviewed'
            WHERE staging_id = ?
            """,
            (staging_id,),
        )

    def mark_interaction_activated(self, staging_id: int, rule_id: int) -> None:
        self.connection.execute(
            """
            UPDATE interaction_import_staging
            SET review_status = 'activated', activated_rule_id = ?
            WHERE staging_id = ?
            """,
            (rule_id, staging_id),
        )

    def find_active_rule_id(self, record: InteractionStagingRecord) -> Optional[int]:
        row = self.connection.execute(
            """
            SELECT rule_id FROM interaction_rules
            WHERE source_name = ?
              AND COALESCE(source_record_id, '') = COALESCE(?, '')
              AND (
                    (ingredient_a_id = ? AND ingredient_b_id = ?)
                    OR (ingredient_a_id = ? AND ingredient_b_id = ?)
              )
              AND active = 1
            """,
            (
                record.source_name,
                record.source_record_id,
                record.ingredient_a_id,
                record.ingredient_b_id,
                record.ingredient_b_id,
                record.ingredient_a_id,
            ),
        ).fetchone()
        return row["rule_id"] if row else None

    def insert_active_rule(self, record: InteractionStagingRecord) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO interaction_rules (
                ingredient_a_id, ingredient_b_id, relation, description,
                severity_if_sourced, source_name, source_url, source_record_id,
                version, review_status, active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'activated', 1)
            """,
            (
                record.ingredient_a_id,
                record.ingredient_b_id,
                record.relation,
                record.description,
                record.severity_if_sourced,
                record.source_name,
                record.source_url,
                record.source_record_id,
                record.version,
            ),
        )
        return cursor.lastrowid

    def list_active_rules(self) -> list[ActivatedRuleSummary]:
        rows = self.connection.execute(
            """
            SELECT rule_id, ingredient_a_id, ingredient_b_id, relation,
                   source_name, active
            FROM interaction_rules
            WHERE active = 1
            ORDER BY rule_id
            """
        ).fetchall()
        return [
            ActivatedRuleSummary(
                rule_id=row["rule_id"],
                ingredient_a_id=row["ingredient_a_id"],
                ingredient_b_id=row["ingredient_b_id"],
                relation=row["relation"],
                source_name=row["source_name"],
                active=row["active"],
            )
            for row in rows
        ]


def _row_to_medication_staging(
    row: sqlite3.Row | None,
) -> Optional[MedicationStagingRecord]:
    if row is None:
        return None
    return MedicationStagingRecord(
        staging_id=row["staging_id"],
        product_name=row["product_name"],
        generic_name=row["generic_name"],
        ingredient_name=row["ingredient_name"],
        rxcui=row["rxcui"],
        source_name=row["source_name"],
        source_record_id=row["source_record_id"],
        dataset_version=row["dataset_version"],
        mapping_status=row["mapping_status"],
        validation_message=row["validation_message"],
        candidate_ingredients=row["candidate_ingredients"],
    )


def _row_to_interaction_staging(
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
