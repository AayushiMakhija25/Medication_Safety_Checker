"""Staging records and import result counts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

STATUS_VALID = "valid"
STATUS_INVALID = "invalid"
STATUS_PENDING = "pending"
STATUS_AMBIGUOUS = "ambiguous"
STATUS_UNRESOLVED = "unresolved"
STATUS_APPROVED = "approved"
REVIEWABLE_MAPPING_STATUSES = (STATUS_UNRESOLVED, STATUS_AMBIGUOUS)

REVIEW_STAGED = "staged"
REVIEW_REVIEWED = "reviewed"
REVIEW_ACTIVATED = "activated"


@dataclass(frozen=True)
class CandidateIngredient:
    name: str
    rxcui: Optional[str] = None


@dataclass
class MedicationReferenceInput:
    product_name: Optional[str]
    generic_name: Optional[str]
    ingredient_name: Optional[str]
    rxcui: Optional[str]
    source_name: Optional[str]
    source_record_id: Optional[str]
    dataset_version: Optional[str]


@dataclass
class MedicationStagingRecord:
    product_name: Optional[str]
    generic_name: Optional[str]
    ingredient_name: Optional[str]
    rxcui: Optional[str]
    source_name: Optional[str]
    source_record_id: Optional[str]
    dataset_version: Optional[str]
    mapping_status: str = STATUS_VALID
    validation_message: Optional[str] = None
    candidate_ingredients: list[CandidateIngredient] = field(default_factory=list)
    staging_id: Optional[int] = None

    @property
    def needs_review(self) -> bool:
        return self.mapping_status in REVIEWABLE_MAPPING_STATUSES

    def map_to(self, name: str, rxcui: Optional[str]) -> None:
        self.ingredient_name = name
        self.rxcui = rxcui

    def mark_invalid(self, message: str) -> None:
        self._set_status(STATUS_INVALID, message)

    def mark_ambiguous(self, candidates: list[CandidateIngredient]) -> None:
        self.candidate_ingredients = candidates
        self._set_status(STATUS_AMBIGUOUS, "Multiple ingredient matches require review.")

    def mark_unresolved(self, message: str) -> None:
        self._set_status(STATUS_UNRESOLVED, message)

    def approve(self, name: str, rxcui: Optional[str]) -> None:
        self.map_to(name, rxcui)
        self._set_status(STATUS_APPROVED, "Mapping approved after review.")

    def _set_status(self, status: str, message: str) -> None:
        self.mapping_status = status
        self.validation_message = message


@dataclass
class InteractionReferenceInput:
    ingredient_a_name: Optional[str]
    ingredient_b_name: Optional[str]
    relation: Optional[str]
    description: Optional[str]
    severity_if_sourced: Optional[str]
    source_name: Optional[str]
    source_url: Optional[str]
    source_record_id: Optional[str]
    version: Optional[str]


@dataclass
class InteractionStagingRecord:
    ingredient_a_name: Optional[str]
    ingredient_b_name: Optional[str]
    relation: Optional[str]
    description: Optional[str]
    severity_if_sourced: Optional[str]
    source_name: Optional[str]
    source_url: Optional[str]
    source_record_id: Optional[str]
    version: Optional[str]
    validation_status: str = STATUS_PENDING
    validation_message: Optional[str] = "Staged for validation."
    review_status: str = REVIEW_STAGED
    ingredient_a_id: Optional[int] = None
    ingredient_b_id: Optional[int] = None
    activated_rule_id: Optional[int] = None
    staging_id: Optional[int] = None

    @property
    def is_valid(self) -> bool:
        return self.validation_status == STATUS_VALID

    @property
    def is_activated(self) -> bool:
        return self.review_status == REVIEW_ACTIVATED

    def mark_invalid(self, message: str) -> None:
        self.validation_status = STATUS_INVALID
        self.validation_message = message

    def mark_valid(self, ingredient_a_id: int, ingredient_b_id: int) -> None:
        self.ingredient_a_id = ingredient_a_id
        self.ingredient_b_id = ingredient_b_id
        self.validation_status = STATUS_VALID
        self.validation_message = "Rule structure is valid."


@dataclass(frozen=True)
class ActivatedRuleSummary:
    rule_id: int
    ingredient_a_id: int
    ingredient_b_id: int
    ingredient_a_name: str
    ingredient_b_name: str
    relation: str
    source_name: Optional[str]
    active: bool


@dataclass
class MedicationImportCounts:
    imported: int = 0
    valid: int = 0
    invalid: int = 0
    ambiguous: int = 0
    unresolved: int = 0

    def add(self, status: str) -> None:
        self.imported += 1
        setattr(self, status, getattr(self, status) + 1)


@dataclass
class InteractionImportCounts:
    staged: int = 0
    invalid: int = 0


@dataclass
class RuleValidationCounts:
    valid: int = 0
    invalid: int = 0
