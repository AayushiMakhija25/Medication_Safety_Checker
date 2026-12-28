"""Persistence for staged medication references."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from typing import Optional

from src.models.import_staging import (
    REVIEWABLE_MAPPING_STATUSES,
    CandidateIngredient,
    MedicationStagingRecord,
)


class MedicationStagingRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def insert(self, record: MedicationStagingRecord) -> int:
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
                _encode_candidates(record.candidate_ingredients),
            ),
        )
        return cursor.lastrowid

    def find_by_id(self, staging_id: int) -> Optional[MedicationStagingRecord]:
        row = self.connection.execute(
            "SELECT * FROM medication_import_staging WHERE staging_id = ?",
            (staging_id,),
        ).fetchone()
        return _row_to_record(row)

    def list_needing_review(self) -> list[MedicationStagingRecord]:
        rows = self.connection.execute(
            """
            SELECT * FROM medication_import_staging
            WHERE mapping_status IN (?, ?)
            ORDER BY staging_id
            """,
            REVIEWABLE_MAPPING_STATUSES,
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def update_mapping(self, record: MedicationStagingRecord) -> None:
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


def _row_to_record(row: sqlite3.Row | None) -> Optional[MedicationStagingRecord]:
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
        candidate_ingredients=_decode_candidates(row["candidate_ingredients"]),
    )


def _encode_candidates(candidates: list[CandidateIngredient]) -> Optional[str]:
    if not candidates:
        return None
    return json.dumps([asdict(candidate) for candidate in candidates])


def _decode_candidates(stored: Optional[str]) -> list[CandidateIngredient]:
    if not stored:
        return []
    return [CandidateIngredient(**item) for item in json.loads(stored)]
