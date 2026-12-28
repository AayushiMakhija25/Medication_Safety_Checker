"""Boundary objects returned by external dataset clients."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class DrugConcept:
    rxcui: str
    name: str
    term_type: Optional[str] = None
    synonym: Optional[str] = None


@dataclass(frozen=True)
class IngredientIdentity:
    name: str
    rxcui: Optional[str] = None


@dataclass(frozen=True)
class LabelSummary:
    generic_name: Optional[str]
    brand_name: Optional[str]
    route: Optional[str]
    dosage_form: Optional[str]
    product_ndc: Optional[str]
    warnings: Optional[str]
    contraindications: Optional[str]
    drug_interactions: Optional[str]
    dosage_text: Optional[str]
    set_id: Optional[str]
    source_url: str


@dataclass(frozen=True)
class CorpusInteraction:
    sentence: Optional[str]
    drug1: Optional[str]
    drug2: Optional[str]
    relation: str
    source_file: Optional[str]
    sentence_id: Optional[str]
    pair_id: Optional[str]


@dataclass(frozen=True)
class InteractionRecord:
    drug_a: str
    drug_b: str
    relation: str
    description: Optional[str]
    severity_if_sourced: Optional[str]
    source_name: str
    source_url: Optional[str]
    source_record_id: Optional[str]
    version: Optional[str]
    review_status: Optional[str]


@dataclass(frozen=True)
class SeedSummary:
    dataset_sources: int
    processed_drugs: int
    medications: int
    dosage_rules: int
    high_priority_rules: int
    ddi_corpus_rules: int
    failed_label_lookups: int
