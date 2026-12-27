"""Persistence for configured dosage rules."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.dosage import DosageRule


class DosageRuleRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def list_active_rules_for_ingredient(self, ingredient_id: int) -> list[DosageRule]:
        rows = self.connection.execute(
            """
            SELECT dosage_rule_id, ingredient_id, formulation, route, population_scope,
                   min_value, max_value, unit, source_url, reviewed_by, review_date, active
            FROM dosage_rules
            WHERE ingredient_id = ? AND active = 1
            ORDER BY dosage_rule_id
            """,
            (ingredient_id,),
        ).fetchall()
        return [_row_to_rule(row) for row in rows]

    def insert_rule(
        self,
        *,
        ingredient_id: int,
        formulation: Optional[str],
        route: Optional[str],
        population_scope: Optional[str],
        min_value: Optional[float],
        max_value: Optional[float],
        unit: Optional[str],
        source_url: Optional[str],
        reviewed_by: Optional[str],
        review_date: Optional[str],
    ) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO dosage_rules (
                ingredient_id, formulation, route, population_scope,
                min_value, max_value, unit, source_url, reviewed_by,
                review_date, active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                ingredient_id,
                formulation,
                route,
                population_scope,
                min_value,
                max_value,
                unit,
                source_url,
                reviewed_by,
                review_date,
            ),
        )
        return cursor.lastrowid

    def find_rule_by_source(
        self, ingredient_id: int, source_url: Optional[str]
    ) -> Optional[int]:
        row = self.connection.execute(
            """
            SELECT dosage_rule_id FROM dosage_rules
            WHERE ingredient_id = ? AND COALESCE(source_url, '') = COALESCE(?, '')
            """,
            (ingredient_id, source_url),
        ).fetchone()
        return row["dosage_rule_id"] if row else None


def _row_to_rule(row: sqlite3.Row) -> DosageRule:
    return DosageRule(
        dosage_rule_id=row["dosage_rule_id"],
        ingredient_id=row["ingredient_id"],
        formulation=row["formulation"],
        route=row["route"],
        population_scope=row["population_scope"],
        min_value=row["min_value"],
        max_value=row["max_value"],
        unit=row["unit"],
        source_url=row["source_url"],
        reviewed_by=row["reviewed_by"],
        review_date=row["review_date"] if "review_date" in row.keys() else None,
        active=bool(row["active"]),
    )
