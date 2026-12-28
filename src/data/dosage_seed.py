"""Idempotent seed of prototype demonstration dosage rules."""

from __future__ import annotations

import sqlite3

from src.data.demo_dosage_rules import (
    DEMO_DOSAGE_REVIEW_DATE,
    DEMO_DOSAGE_REVIEWER,
    DEMO_DOSAGE_RULES,
    DEMO_DOSAGE_SOURCE,
    DemoDosageRule,
)
from src.database.audit_repository import AuditRepository
from src.database.dosage_rule_repository import DosageRuleRepository
from src.database.ingredient_repository import IngredientRepository


def seed_demo_dosage_rules(connection: sqlite3.Connection) -> int:
    ingredients = IngredientRepository(connection)
    rules = DosageRuleRepository(connection)
    with connection:
        inserted = sum(
            _seed_rule(item, ingredients, rules) for item in DEMO_DOSAGE_RULES
        )
        if inserted:
            AuditRepository(connection).record(
                "seed_demo_dosage_rules",
                entity_type="dosage_rule",
            )
    return inserted


def _seed_rule(
    item: DemoDosageRule,
    ingredients: IngredientRepository,
    rules: DosageRuleRepository,
) -> bool:
    ingredient_id = ingredients.ensure(item.ingredient_name, item.rxcui)
    source_url = f"{DEMO_DOSAGE_SOURCE}/{item.ingredient_name}"
    if rules.has_rule_from_source(ingredient_id, source_url):
        return False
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
    return True
