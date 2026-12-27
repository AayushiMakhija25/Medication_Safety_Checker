"""Staging records and import result counts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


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
    mapping_status: str
    validation_message: Optional[str] = None
    candidate_ingredients: Optional[str] = None
    staging_id: Optional[int] = None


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
    validation_status: str
    validation_message: Optional[str]
    review_status: str
    ingredient_a_id: Optional[int] = None
    ingredient_b_id: Optional[int] = None
    activated_rule_id: Optional[int] = None
    staging_id: Optional[int] = None


@dataclass(frozen=True)
class ActivatedRuleSummary:
    rule_id: int
    ingredient_a_id: int
    ingredient_b_id: int
    relation: str
    source_name: Optional[str]
    active: int


@dataclass
class MedicationImportCounts:
    imported: int = 0
    valid: int = 0
    invalid: int = 0
    ambiguous: int = 0
    unresolved: int = 0
    approved: int = 0


@dataclass
class InteractionImportCounts:
    staged: int = 0
    invalid: int = 0


@dataclass
class RuleValidationCounts:
    valid: int = 0
    invalid: int = 0
