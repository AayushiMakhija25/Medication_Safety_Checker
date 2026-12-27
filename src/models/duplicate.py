"""Duplicate-ingredient grouping and finding records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.models.interaction import SCREENING_LIMITATION
from src.models.patient_medication import PatientMedication
from src.models.safety_alert import SafetyAlert

DUPLICATE_REASON = "Two or more active records map to the same ingredient."
DUPLICATE_RULE_PREFIX = "DUPLICATE-INGREDIENT"


@dataclass(frozen=True)
class IngredientGroup:
    ingredient_id: int
    ingredient_name: str
    rxcui: Optional[str]
    records: tuple[PatientMedication, ...]

    @property
    def product_names(self) -> tuple[str, ...]:
        return tuple(record.product_name for record in self.records)


@dataclass(frozen=True)
class DuplicateFinding:
    ingredient_id: int
    ingredient_name: str
    rxcui: Optional[str]
    records: tuple[PatientMedication, ...]
    reason: str = DUPLICATE_REASON

    @property
    def product_names(self) -> tuple[str, ...]:
        return tuple(record.product_name for record in self.records)

    @property
    def rule_id(self) -> str:
        return f"{DUPLICATE_RULE_PREFIX}-{self.ingredient_id}"


@dataclass
class DuplicateCheckResult:
    patient_id: int
    analysis_id: Optional[int]
    active_medication_count: int
    groups: list[IngredientGroup] = field(default_factory=list)
    findings: list[DuplicateFinding] = field(default_factory=list)
    unmapped_products: list[str] = field(default_factory=list)
    stored_alerts: list[SafetyAlert] = field(default_factory=list)
    limitation_note: str = SCREENING_LIMITATION
