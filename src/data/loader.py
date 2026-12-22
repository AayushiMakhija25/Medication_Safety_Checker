"""Load external dataset content into the local SQLite database."""

from __future__ import annotations

import sqlite3

from src.data.ddi_corpus_client import DDICorpusClient
from src.data.high_priority_ddi import as_interaction_records
from src.data.models import InteractionRecord, SeedSummary
from src.data.openfda_client import OpenFDAClient
from src.data.rxnorm_client import RxNormClient
from src.data.sources import (
    DATASET_SOURCES,
    DATASET_VERSION,
    DDI_CORPUS_SOURCE_NAME,
    DDI_CORPUS_SOURCE_URL,
)
from src.database.dataset_repository import DatasetRepository, store_search_results
from src.database.db_connection import get_connection
from src.exceptions import ExternalSourceError

DEFAULT_DDI_SAMPLE_SIZE = 25
DDI_CORPUS_REVIEW_STATUS = "demo_unreviewed"
DRUG_SEARCH_LIMIT = 3


class DatasetSeeder:
    def __init__(
        self,
        connection: sqlite3.Connection,
        *,
        rxnorm: RxNormClient | None = None,
        openfda: OpenFDAClient | None = None,
        ddi_corpus: DDICorpusClient | None = None,
    ):
        self.repository = DatasetRepository(connection)
        self.connection = connection
        self.rxnorm = rxnorm or RxNormClient()
        self.openfda = openfda or OpenFDAClient()
        self.ddi_corpus = ddi_corpus or DDICorpusClient()

    def seed(self, ddi_sample_size: int = DEFAULT_DDI_SAMPLE_SIZE) -> SeedSummary:
        self.repository.upsert_sources(DATASET_SOURCES)
        drug_names = _literature_drug_names()
        rxnorm_counts = self._seed_medications_and_labels(drug_names)
        high_priority_count = self._seed_interaction_records(as_interaction_records())
        ddi_corpus_count = self._seed_ddi_corpus_sample(ddi_sample_size)
        self.connection.commit()
        return SeedSummary(
            dataset_sources=len(DATASET_SOURCES),
            ingredients=rxnorm_counts["ingredients"],
            medications=rxnorm_counts["medications"],
            dosage_rules=rxnorm_counts["dosage_rules"],
            high_priority_rules=high_priority_count,
            ddi_corpus_rules=ddi_corpus_count,
        )

    def _seed_medications_and_labels(self, drug_names: list[str]) -> dict[str, int]:
        counts = {"ingredients": 0, "medications": 0, "dosage_rules": 0}
        for name in drug_names:
            ingredient_id = self._ensure_ingredient(name)
            counts["ingredients"] += 1
            counts["medications"] += self._store_medications(name, ingredient_id)
            if self._store_label_dosage_rule(name, ingredient_id):
                counts["dosage_rules"] += 1
        return counts

    def _store_medications(self, name: str, ingredient_id: int) -> int:
        drugs = self.rxnorm.search_drugs(name, limit=DRUG_SEARCH_LIMIT)
        identity = self.rxnorm.resolve_ingredient(name)
        return store_search_results(
            self.repository,
            generic_name=name,
            ingredient_id=ingredient_id,
            drugs=drugs,
            fallback_name=identity.name,
            fallback_rxcui=identity.rxcui,
        )

    def _store_label_dosage_rule(self, name: str, ingredient_id: int) -> bool:
        try:
            label = self.openfda.lookup_label(name)
        except ExternalSourceError:
            return False
        if label is None:
            return False

        summary = self.openfda.extract_dosage_summary(label)
        self.repository.apply_label_form(ingredient_id, summary)
        return self.repository.insert_dosage_rule_if_missing(ingredient_id, summary)

    def _seed_interaction_records(self, records: list[InteractionRecord]) -> int:
        inserted = 0
        for record in records:
            if self._store_interaction(record):
                inserted += 1
        return inserted

    def _seed_ddi_corpus_sample(self, sample_size: int) -> int:
        fetch_length = max(sample_size * 2, 40)
        rows = self.ddi_corpus.fetch_rows(length=fetch_length, exclude_none=True)
        inserted = 0
        for row in rows:
            if inserted >= sample_size:
                break
            record = _corpus_row_to_record(row)
            if record is None:
                continue
            if self._store_interaction(record):
                inserted += 1
        return inserted

    def _store_interaction(self, record: InteractionRecord) -> bool:
        ingredient_a_id = self._ensure_ingredient(record.drug_a)
        ingredient_b_id = self._ensure_ingredient(record.drug_b)
        return self.repository.insert_interaction_rule(
            ingredient_a_id, ingredient_b_id, record
        )

    def _ensure_ingredient(self, name: str) -> int:
        existing_id = self._find_ingredient_id_by_name(name)
        if existing_id is not None:
            return existing_id

        identity = self.rxnorm.resolve_ingredient(name.strip())
        existing_id = self._find_ingredient_id_by_rxcui(identity.rxcui)
        if existing_id is not None:
            return existing_id
        return self._create_ingredient(identity.name, identity.rxcui)

    def _find_ingredient_id_by_name(self, name: str) -> int | None:
        return self.repository.find_ingredient_id_by_name(name.strip())

    def _find_ingredient_id_by_rxcui(self, rxcui: str | None) -> int | None:
        if not rxcui:
            return None
        return self.repository.find_ingredient_id_by_rxcui(rxcui)

    def _create_ingredient(self, name: str, rxcui: str | None) -> int:
        return self.repository.insert_ingredient(name, rxcui)


def seed_datasets(
    *,
    ddi_sample_size: int = DEFAULT_DDI_SAMPLE_SIZE,
    connection: sqlite3.Connection | None = None,
) -> dict[str, int]:
    owns_connection = connection is None
    connection = connection or get_connection()
    try:
        summary = DatasetSeeder(connection).seed(ddi_sample_size)
        return summary.__dict__
    finally:
        if owns_connection:
            connection.close()


def _literature_drug_names() -> list[str]:
    records = as_interaction_records()
    names = {record.drug_a for record in records} | {record.drug_b for record in records}
    return sorted(names)


def _corpus_row_to_record(row) -> InteractionRecord | None:
    drug1 = (row.drug1 or "").strip()
    drug2 = (row.drug2 or "").strip()
    if not drug1 or not drug2:
        return None
    return InteractionRecord(
        drug_a=drug1,
        drug_b=drug2,
        relation=row.relation,
        description=row.sentence,
        severity_if_sourced=None,
        source_name=DDI_CORPUS_SOURCE_NAME,
        source_url=DDI_CORPUS_SOURCE_URL,
        source_record_id=row.pair_id,
        version=DATASET_VERSION,
        review_status=DDI_CORPUS_REVIEW_STATUS,
    )
