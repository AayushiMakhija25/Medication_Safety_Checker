"""Interaction checking results and activated rule records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.models.safety_alert import SEVERITY_NOT_SUPPLIED, SafetyAlert

NO_MATCH_MESSAGE = "No configured interaction match."
SCREENING_LIMITATION = (
    "Absence of an alert does not prove the medication list is safe."
)


@dataclass(frozen=True)
class IngredientPair:
    ingredient_a_id: int
    ingredient_b_id: int
    ingredient_a_name: str
    ingredient_b_name: str

    @property
    def key(self) -> tuple[int, int]:
        return tuple(sorted((self.ingredient_a_id, self.ingredient_b_id)))


@dataclass(frozen=True)
class ActivatedInteractionRule:
    rule_id: int
    ingredient_a_id: int
    ingredient_b_id: int
    relation: str
    description: Optional[str]
    severity_if_sourced: Optional[str]
    source_name: Optional[str]
    source_url: Optional[str]
    source_record_id: Optional[str]
    version: Optional[str]
    review_status: Optional[str]


@dataclass(frozen=True)
class InteractionFinding:
    pair: IngredientPair
    product_names: tuple[str, ...]
    rule_id: int
    relation: str
    description: Optional[str]
    source_name: Optional[str]
    source_url: Optional[str]
    source_record_id: Optional[str]
    dataset_version: Optional[str]
    review_status: Optional[str]
    severity_if_sourced: Optional[str]

    @property
    def severity_label(self) -> str:
        if self.severity_if_sourced:
            return self.severity_if_sourced
        return SEVERITY_NOT_SUPPLIED


@dataclass(frozen=True)
class PairCheckResult:
    pair: IngredientPair
    matched: bool
    message: str


@dataclass
class InteractionCheckResult:
    patient_id: int
    analysis_id: Optional[int]
    active_medication_count: int
    pairs: list[IngredientPair] = field(default_factory=list)
    findings: list[InteractionFinding] = field(default_factory=list)
    unmatched_pairs: list[PairCheckResult] = field(default_factory=list)
    unmapped_products: list[str] = field(default_factory=list)
    stored_alerts: list[SafetyAlert] = field(default_factory=list)
    limitation_note: str = SCREENING_LIMITATION
