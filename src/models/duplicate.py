"""Duplicate-ingredient grouping and finding records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.models.patient_medication import PatientMedication
from src.models.safety_alert import SCREENING_LIMITATION, SafetyAlert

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

    @property
    def identifier(self) -> str:
        return self.rxcui or str(self.ingredient_id)

    @property
    def is_duplicated(self) -> bool:
        return len(self.records) > 1


@dataclass(frozen=True)
class DuplicateFinding:
    group: IngredientGroup
    reason: str = DUPLICATE_REASON

    @property
    def rule_id(self) -> str:
        return f"{DUPLICATE_RULE_PREFIX}-{self.group.ingredient_id}"

    @property
    def alert_message(self) -> str:
        doses = "; ".join(
            f"{record.product_name} {record.dose_value} {record.dose_unit}"
            for record in self.group.records
        )
        return (
            f"Products: {' + '.join(self.group.product_names)}. "
            f"Ingredient: {self.group.ingredient_name} ({self.group.identifier}). "
            f"Doses: {doses}. {self.reason}"
        )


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
