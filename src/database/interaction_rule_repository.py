"""Persistence for activated interaction rules."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.interaction import ActivatedInteractionRule


class InteractionRuleRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def find_active_rule_for_pair(
        self, ingredient_a_id: int, ingredient_b_id: int
    ) -> Optional[ActivatedInteractionRule]:
        row = self.connection.execute(
            """
            SELECT rule_id, ingredient_a_id, ingredient_b_id, relation, description,
                   severity_if_sourced, source_name, source_url, source_record_id,
                   version, review_status
            FROM interaction_rules
            WHERE active = 1
              AND (
                    (ingredient_a_id = ? AND ingredient_b_id = ?)
                    OR (ingredient_a_id = ? AND ingredient_b_id = ?)
              )
            ORDER BY rule_id
            LIMIT 1
            """,
            (
                ingredient_a_id,
                ingredient_b_id,
                ingredient_b_id,
                ingredient_a_id,
            ),
        ).fetchone()
        return _row_to_rule(row)


def _row_to_rule(row: sqlite3.Row | None) -> Optional[ActivatedInteractionRule]:
    if row is None:
        return None
    return ActivatedInteractionRule(
        rule_id=row["rule_id"],
        ingredient_a_id=row["ingredient_a_id"],
        ingredient_b_id=row["ingredient_b_id"],
        relation=row["relation"],
        description=row["description"],
        severity_if_sourced=row["severity_if_sourced"],
        source_name=row["source_name"],
        source_url=row["source_url"],
        source_record_id=row["source_record_id"],
        version=row["version"],
        review_status=row["review_status"],
    )
