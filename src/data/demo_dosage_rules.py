"""
Prototype demonstration dosage ranges.

These records are educational sample rules for the console prototype.
They are not clinical dosing recommendations and must not be used for care.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

DEMO_DOSAGE_REVIEWER = "prototype demonstration rule"
DEMO_DOSAGE_REVIEW_DATE = "2026-01-01"
DEMO_DOSAGE_SOURCE = "https://example.test/prototype-dosage-rules"


@dataclass(frozen=True)
class DemoDosageRule:
    ingredient_name: str
    rxcui: str
    formulation: Optional[str]
    route: str
    population_scope: str
    min_value: float
    max_value: float
    unit: str


DEMO_DOSAGE_RULES = [
    DemoDosageRule(
        ingredient_name="atorvastatin",
        rxcui="83367",
        formulation=None,
        route="oral",
        population_scope="adult",
        min_value=10.0,
        max_value=80.0,
        unit="mg",
    ),
    DemoDosageRule(
        ingredient_name="metformin",
        rxcui="6809",
        formulation=None,
        route="oral",
        population_scope="adult",
        min_value=500.0,
        max_value=2000.0,
        unit="mg",
    ),
    DemoDosageRule(
        ingredient_name="warfarin",
        rxcui="11289",
        formulation=None,
        route="oral",
        population_scope="adult",
        min_value=1.0,
        max_value=10.0,
        unit="mg",
    ),
]
