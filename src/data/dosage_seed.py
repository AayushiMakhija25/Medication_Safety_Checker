"""Idempotent seed of prototype demonstration dosage rules."""

from __future__ import annotations

import sqlite3

from src.data.demo_dosage_rules import (
    DEMO_DOSAGE_REVIEW_DATE,
    DEMO_DOSAGE_REVIEWER,
    DEMO_DOSAGE_RULES,
    DEMO_DOSAGE_SOURCE,
)
from src.database.audit_repository import AuditRepository
from src.database.dataset_repository import DatasetRepository
from src.database.dosage_rule_repository import DosageRuleRepository


def seed_demo_dosage_rules(connection: sqlite3.Connection) -> int:
    catalog = DatasetRepository(connection)
    rules = DosageRuleRepository(connection)
    inserted = 0
    for item in DEMO_DOSAGE_RULES:
        ingredient_id = catalog.insert_ingredient(item.ingredient_name, item.rxcui)
        source_url = f"{DEMO_DOSAGE_SOURCE}/{item.ingredient_name}"
        if rules.find_rule_by_source(ingredient_id, source_url) is not None:
            continue
        rules.insert_rule(
            ingredient_id=ingredient_id,
            formulation=item.formulation,
            route=item.route,
            population_scope=item.population_scope,
            min_value=item.min_value,
            max_value=item.max_value,
            unit=item.unit,
            source_url=source_url,
            reviewed_by=DEMO_DOSAGE_REVIEWER,
            review_date=DEMO_DOSAGE_REVIEW_DATE,
        )
        inserted += 1
    if inserted:
        AuditRepository(connection).record(
            "seed_demo_dosage_rules",
            entity_type="dosage_rule",
        )
    connection.commit()
    return inserted
