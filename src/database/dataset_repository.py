"""Persistence for seeded dataset content."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Optional

from src.data.models import DrugConcept, InteractionRecord, LabelSummary
from src.data.sources import DATASET_VERSION, DatasetSource


class DatasetRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def upsert_sources(self, sources: list[DatasetSource]) -> None:
        self.connection.executemany(
            """
            INSERT INTO dataset_sources (
                name, description, source_url, license_note, project_use,
                dataset_version, retrieved_at
            )
            VALUES (
                :name, :description, :source_url, :license_note, :project_use,
                :dataset_version, :retrieved_at
            )
            ON CONFLICT(name) DO UPDATE SET
                description=excluded.description,
                source_url=excluded.source_url,
                license_note=excluded.license_note,
                project_use=excluded.project_use,
                dataset_version=excluded.dataset_version,
                retrieved_at=excluded.retrieved_at
            """,
            [
                {
                    "name": source.name,
                    "description": source.description,
                    "source_url": source.source_url,
                    "license_note": source.license_note,
                    "project_use": source.project_use,
                    "dataset_version": DATASET_VERSION,
                    "retrieved_at": date.today().isoformat(),
                }
                for source in sources
            ],
        )

    def find_ingredient_id_by_name(self, name: str) -> Optional[int]:
        row = self.connection.execute(
            "SELECT ingredient_id FROM ingredients WHERE lower(name) = lower(?)",
            (name,),
        ).fetchone()
        return row["ingredient_id"] if row else None

    def find_ingredient_id_by_rxcui(self, rxcui: str) -> Optional[int]:
        row = self.connection.execute(
            "SELECT ingredient_id FROM ingredients WHERE rxcui = ?",
            (rxcui,),
        ).fetchone()
        return row["ingredient_id"] if row else None

    def insert_ingredient(self, name: str, rxcui: Optional[str]) -> int:
        existing_id = self.find_ingredient_id_by_name(name)
        rxcui_owner = self.find_ingredient_id_by_rxcui(rxcui) if rxcui else None
        if existing_id is not None:
            if rxcui and rxcui_owner is None:
                self.connection.execute(
                    "UPDATE ingredients SET rxcui = ? WHERE ingredient_id = ? AND rxcui IS NULL",
                    (rxcui, existing_id),
                )
            return existing_id
        if rxcui_owner is not None:
            return rxcui_owner
        cursor = self.connection.execute(
            "INSERT INTO ingredients (name, rxcui) VALUES (?, ?)",
            (name, rxcui),
        )
        return cursor.lastrowid

    def upsert_medication(
        self,
        *,
        product_name: str,
        generic_name: Optional[str],
        ingredient_id: Optional[int],
        rxcui: Optional[str],
    ) -> None:
        existing_id = self._find_medication_id(product_name)
        if existing_id is None:
            self.connection.execute(
                """
                INSERT INTO medications (
                    product_name, generic_name, ingredient_id, rxcui
                ) VALUES (?, ?, ?, ?)
                """,
                (product_name, generic_name, ingredient_id, rxcui),
            )
            return

        self.connection.execute(
            """
            UPDATE medications
            SET generic_name = COALESCE(?, generic_name),
                ingredient_id = COALESCE(?, ingredient_id),
                rxcui = COALESCE(?, rxcui)
            WHERE medication_id = ?
            """,
            (generic_name, ingredient_id, rxcui, existing_id),
        )

    def apply_label_form(self, ingredient_id: int, summary: LabelSummary) -> None:
        if not summary.dosage_form and not summary.route:
            return
        self.connection.execute(
            """
            UPDATE medications
            SET dosage_form = COALESCE(dosage_form, ?),
                route = COALESCE(route, ?)
            WHERE ingredient_id = ?
              AND medication_id NOT IN (SELECT medication_id FROM patient_medications)
            """,
            (summary.dosage_form, summary.route, ingredient_id),
        )

    def insert_dosage_rule_if_missing(
        self, ingredient_id: int, summary: LabelSummary
    ) -> bool:
        existing = self.connection.execute(
            """
            SELECT dosage_rule_id FROM dosage_rules
            WHERE ingredient_id = ? AND source_url = ?
            """,
            (ingredient_id, summary.source_url),
        ).fetchone()
        if existing:
            return False

        self.connection.execute(
            """
            INSERT INTO dosage_rules (
                ingredient_id, formulation, route, population_scope,
                min_value, max_value, unit, source_url, reviewed_by, active
            ) VALUES (?, ?, ?, ?, NULL, NULL, NULL, ?, ?, 1)
            """,
            (
                ingredient_id,
                summary.dosage_form,
                summary.route,
                summary.dosage_text,
                summary.source_url,
                "openFDA label import",
            ),
        )
        return True

    def insert_interaction_rule(
        self,
        ingredient_a_id: int,
        ingredient_b_id: int,
        record: InteractionRecord,
    ) -> bool:
        existing = self.connection.execute(
            """
            SELECT rule_id FROM interaction_rules
            WHERE source_name = ?
              AND COALESCE(source_record_id, '') = COALESCE(?, '')
              AND ingredient_a_id = ?
              AND ingredient_b_id = ?
            """,
            (
                record.source_name,
                record.source_record_id,
                ingredient_a_id,
                ingredient_b_id,
            ),
        ).fetchone()
        if existing:
            return False

        self.connection.execute(
            """
            INSERT INTO interaction_rules (
                ingredient_a_id, ingredient_b_id, relation, description,
                severity_if_sourced, source_name, source_url, source_record_id,
                version, review_status, active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                ingredient_a_id,
                ingredient_b_id,
                record.relation,
                record.description,
                record.severity_if_sourced,
                record.source_name,
                record.source_url,
                record.source_record_id,
                record.version,
                record.review_status,
            ),
        )
        return True

    def _find_medication_id(self, product_name: str) -> Optional[int]:
        row = self.connection.execute(
            """
            SELECT medication_id FROM medications
            WHERE lower(product_name) = lower(?)
              AND medication_id NOT IN (SELECT medication_id FROM patient_medications)
            ORDER BY medication_id
            """,
            (product_name,),
        ).fetchone()
        return row["medication_id"] if row else None


def store_search_results(
    repository: DatasetRepository,
    *,
    generic_name: str,
    ingredient_id: int,
    drugs: list[DrugConcept],
    fallback_name: str,
    fallback_rxcui: Optional[str],
) -> int:
    if drugs:
        for drug in drugs:
            repository.upsert_medication(
                product_name=drug.name,
                generic_name=generic_name,
                ingredient_id=ingredient_id,
                rxcui=drug.rxcui,
            )
        return len(drugs)

    repository.upsert_medication(
        product_name=fallback_name,
        generic_name=generic_name,
        ingredient_id=ingredient_id,
        rxcui=fallback_rxcui,
    )
    return 1
