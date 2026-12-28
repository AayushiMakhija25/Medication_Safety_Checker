"""Interaction checking results and activated rule records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.models.safety_alert import (
    SCREENING_LIMITATION,
    SEVERITY_NOT_SUPPLIED,
    SafetyAlert,
)

NO_MATCH_MESSAGE = "No configured interaction match."
DEFAULT_REASON = "Matching interaction record found in imported rule set."


@dataclass(frozen=True)
class IngredientPair:
    ingredient_a_id: int
    ingredient_b_id: int
    ingredient_a_name: str
    ingredient_b_name: str

    @property
    def key(self) -> tuple[int, int]:
        return tuple(sorted((self.ingredient_a_id, self.ingredient_b_id)))

    @property
    def label(self) -> str:
        return f"{self.ingredient_a_name} + {self.ingredient_b_name}"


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
    rule: ActivatedInteractionRule

    @property
    def severity_label(self) -> str:
        return self.rule.severity_if_sourced or SEVERITY_NOT_SUPPLIED

    @property
    def reason(self) -> str:
        return self.rule.description or DEFAULT_REASON

    @property
    def alert_message(self) -> str:
        return (
            f"Medicines: {' + '.join(self.product_names)}. "
            f"Ingredients: {self.pair.label}. "
            f"Relation: {self.rule.relation}. "
            f"{self.reason} "
            f"Source record: {self.rule.source_record_id or 'not supplied'}. "
            f"Dataset version: {self.rule.version or 'not supplied'}."
        )


@dataclass(frozen=True)
class UnmatchedPair:
    pair: IngredientPair
    message: str = NO_MATCH_MESSAGE


@dataclass
class InteractionCheckResult:
    patient_id: int
    analysis_id: Optional[int]
    active_medication_count: int
    pairs: list[IngredientPair] = field(default_factory=list)
    findings: list[InteractionFinding] = field(default_factory=list)
    unmatched_pairs: list[UnmatchedPair] = field(default_factory=list)
    unmapped_products: list[str] = field(default_factory=list)
    stored_alerts: list[SafetyAlert] = field(default_factory=list)
    limitation_note: str = SCREENING_LIMITATION
