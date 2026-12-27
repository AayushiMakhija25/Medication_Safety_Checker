"""Dosage rule records and validation results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.models.interaction import SCREENING_LIMITATION
from src.models.safety_alert import SafetyAlert

STATUS_PASS = "pass"
STATUS_OUT_OF_RANGE = "out_of_range"
STATUS_NOT_EVALUATED = "not_evaluated"
NOT_EVALUATED_MESSAGE = "Unable to evaluate with available information."
PASS_MESSAGE = "Dose is within the configured source-backed range."
OUT_OF_RANGE_MESSAGE = "Dose is outside the configured source-backed range."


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


@dataclass(frozen=True)
class DosageCheckItem:
    patient_medication_id: int
    product_name: str
    ingredient_id: Optional[int]
    ingredient_name: Optional[str]
    entered_dose: float
    entered_unit: str
    status: str
    message: str
    rule_id: Optional[int] = None
    converted_dose: Optional[float] = None
    rule_unit: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    source_url: Optional[str] = None
    reviewed_by: Optional[str] = None
    review_date: Optional[str] = None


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
