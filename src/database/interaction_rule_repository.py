"""Persistence for interaction rules."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.data.models import InteractionRecord
from src.models.import_staging import (
    REVIEW_ACTIVATED,
    ActivatedRuleSummary,
    InteractionStagingRecord,
)
from src.models.interaction import ActivatedInteractionRule

_PAIR_MATCH = """(
    (ingredient_a_id = ? AND ingredient_b_id = ?)
    OR (ingredient_a_id = ? AND ingredient_b_id = ?)
)"""


class InteractionRuleRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def find_active_rule_for_pair(
        self, ingredient_a_id: int, ingredient_b_id: int
    ) -> Optional[ActivatedInteractionRule]:
        row = self.connection.execute(
            f"""
            SELECT rule_id, ingredient_a_id, ingredient_b_id, relation, description,
                   severity_if_sourced, source_name, source_url, source_record_id,
                   version, review_status
            FROM interaction_rules
            WHERE active = 1 AND {_PAIR_MATCH}
            ORDER BY rule_id
            LIMIT 1
            """,
            _pair_params(ingredient_a_id, ingredient_b_id),
        ).fetchone()
        return _row_to_rule(row) if row else None

    def find_active_rule_id(self, record: InteractionStagingRecord) -> Optional[int]:
        row = self.connection.execute(
            f"""
            SELECT rule_id FROM interaction_rules
            WHERE source_name = ?
              AND COALESCE(source_record_id, '') = COALESCE(?, '')
              AND {_PAIR_MATCH}
              AND active = 1
            """,
            (
                record.source_name,
                record.source_record_id,
                *_pair_params(record.ingredient_a_id, record.ingredient_b_id),
            ),
        ).fetchone()
        return row["rule_id"] if row else None

    def insert_active_rule(self, record: InteractionStagingRecord) -> int:
        return self._insert(
            record.ingredient_a_id,
            record.ingredient_b_id,
            record,
            review_status=REVIEW_ACTIVATED,
            active=True,
        )

    def insert_inactive_rule_if_missing(
        self, ingredient_a_id: int, ingredient_b_id: int, record: InteractionRecord
    ) -> bool:
        existing = self.connection.execute(
            f"""
            SELECT 1 FROM interaction_rules
            WHERE source_name = ?
              AND COALESCE(source_record_id, '') = COALESCE(?, '')
              AND {_PAIR_MATCH}
            """,
            (
                record.source_name,
                record.source_record_id,
                *_pair_params(ingredient_a_id, ingredient_b_id),
            ),
        ).fetchone()
        if existing:
            return False
        self._insert(
            ingredient_a_id,
            ingredient_b_id,
            record,
            review_status=record.review_status,
            active=False,
        )
        return True

    def list_active_rules(self) -> list[ActivatedRuleSummary]:
        rows = self.connection.execute(
            """
            SELECT r.rule_id, r.ingredient_a_id, r.ingredient_b_id, r.relation,
                   r.source_name, r.active,
                   a.name AS ingredient_a_name, b.name AS ingredient_b_name
            FROM interaction_rules r
            JOIN ingredients a ON a.ingredient_id = r.ingredient_a_id
            JOIN ingredients b ON b.ingredient_id = r.ingredient_b_id
            WHERE r.active = 1
            ORDER BY r.rule_id
            """
        ).fetchall()
        return [_row_to_summary(row) for row in rows]

    def _insert(
        self,
        ingredient_a_id: int,
        ingredient_b_id: int,
        record: InteractionRecord | InteractionStagingRecord,
        *,
        review_status: Optional[str],
        active: bool,
    ) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO interaction_rules (
                ingredient_a_id, ingredient_b_id, relation, description,
                severity_if_sourced, source_name, source_url, source_record_id,
                version, review_status, active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                review_status,
                int(active),
            ),
        )
        return cursor.lastrowid


def _pair_params(ingredient_a_id: int, ingredient_b_id: int) -> tuple[int, ...]:
    return (ingredient_a_id, ingredient_b_id, ingredient_b_id, ingredient_a_id)


def _row_to_summary(row: sqlite3.Row) -> ActivatedRuleSummary:
    return ActivatedRuleSummary(
        rule_id=row["rule_id"],
        ingredient_a_id=row["ingredient_a_id"],
        ingredient_b_id=row["ingredient_b_id"],
        ingredient_a_name=row["ingredient_a_name"],
        ingredient_b_name=row["ingredient_b_name"],
        relation=row["relation"],
        source_name=row["source_name"],
        active=bool(row["active"]),
    )


def _row_to_rule(row: sqlite3.Row) -> ActivatedInteractionRule:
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
