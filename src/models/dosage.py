"""Dosage rule records and validation results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.models.patient_medication import PatientMedication
from src.models.safety_alert import SCREENING_LIMITATION, SafetyAlert

STATUS_PASS = "pass"
STATUS_OUT_OF_RANGE = "out_of_range"
STATUS_NOT_EVALUATED = "not_evaluated"
NOT_EVALUATED_MESSAGE = "Unable to evaluate with available information."
PASS_MESSAGE = "Dose is within the configured source-backed range."
OUT_OF_RANGE_MESSAGE = "Dose is outside the configured source-backed range."
NO_MAPPING_MESSAGE = "Medication has no ingredient mapping."
NO_RULE_MESSAGE = "No applicable reviewed dosage rule is configured."
NO_RANGE_MESSAGE = "Applicable rule does not include a numeric range and unit."
INCOMPATIBLE_UNIT_MESSAGE = "Dose unit is incompatible with the configured rule unit."


@dataclass(frozen=True)
class DosageRule:
    dosage_rule_id: int
    ingredient_id: int
    formulation: Optional[str]
    route: Optional[str]
    population_scope: Optional[str]
    min_value: Optional[float]
    max_value: Optional[float]
    unit: Optional[str]
    source_url: Optional[str]
    reviewed_by: Optional[str]
    review_date: Optional[str]
    active: bool

    @property
    def has_range(self) -> bool:
        has_bound = self.min_value is not None or self.max_value is not None
        return bool(self.unit) and has_bound

    def contains(self, value: float) -> bool:
        above_minimum = self.min_value is None or value >= self.min_value
        below_maximum = self.max_value is None or value <= self.max_value
        return above_minimum and below_maximum


@dataclass(frozen=True)
class DosageCheckItem:
    record: PatientMedication
    status: str
    message: str
    rule: Optional[DosageRule] = None
    converted_dose: Optional[float] = None

    @property
    def alert_message(self) -> str:
        rule = self.rule
        return (
            f"Product: {self.record.product_name}. "
            f"Entered dose: {self.record.dose_value} {self.record.dose_unit}. "
            f"Compared dose: {self.converted_dose} {rule.unit}. "
            f"Range: {_bound(rule.min_value)} to {_bound(rule.max_value)} {rule.unit}. "
            f"{self.message} Source: {rule.source_url or 'not supplied'}. "
            f"Review date: {rule.review_date or 'not supplied'}."
        )


@dataclass
class DosageCheckResult:
    patient_id: int
    analysis_id: Optional[int]
    active_medication_count: int
    items: list[DosageCheckItem] = field(default_factory=list)
    stored_alerts: list[SafetyAlert] = field(default_factory=list)
    limitation_note: str = SCREENING_LIMITATION

    @property
    def findings(self) -> list[DosageCheckItem]:
        return [item for item in self.items if item.status == STATUS_OUT_OF_RANGE]


def _bound(value: Optional[float]) -> str:
    return "unbounded" if value is None else str(value)
