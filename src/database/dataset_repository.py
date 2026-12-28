"""Persistence for seeded dataset content."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Optional

from src.data.models import DrugConcept, LabelSummary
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

    def store_search_results(
        self,
        *,
        generic_name: str,
        ingredient_id: int,
        drugs: list[DrugConcept],
        fallback_name: str,
        fallback_rxcui: Optional[str],
    ) -> int:
        entries = [(drug.name, drug.rxcui) for drug in drugs] or [
            (fallback_name, fallback_rxcui)
        ]
        for product_name, rxcui in entries:
            self.upsert_medication(
                product_name=product_name,
                generic_name=generic_name,
                ingredient_id=ingredient_id,
                rxcui=rxcui,
            )
        return len(entries)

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
