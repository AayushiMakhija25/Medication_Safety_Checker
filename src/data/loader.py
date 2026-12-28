"""Load external dataset content into the local SQLite database."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.data.ddi_corpus_client import DDICorpusClient, to_interaction_record
from src.data.high_priority_ddi import as_interaction_records
from src.data.models import InteractionRecord, SeedSummary
from src.data.openfda_client import OpenFDAClient
from src.data.rxnorm_client import RxNormClient
from src.data.sources import DATASET_SOURCES
from src.database.audit_repository import AuditRepository
from src.database.dataset_repository import DatasetRepository
from src.database.dosage_rule_repository import DosageRuleRepository
from src.database.ingredient_repository import IngredientRepository
from src.database.interaction_rule_repository import InteractionRuleRepository
from src.exceptions import ExternalSourceError
from src.utils.app_logging import get_logger

DEFAULT_DDI_SAMPLE_SIZE = 25
MIN_DDI_FETCH_LENGTH = 40
DRUG_SEARCH_LIMIT = 3
LABEL_IMPORT_REVIEWER = "openFDA label import"


@dataclass
class MedicationSeedCounts:
    processed_drugs: int = 0
    medications: int = 0
    dosage_rules: int = 0
    failed_label_lookups: int = 0


class DatasetSeeder:
    def __init__(
        self,
        connection: sqlite3.Connection,
        *,
        rxnorm: RxNormClient | None = None,
        openfda: OpenFDAClient | None = None,
        ddi_corpus: DDICorpusClient | None = None,
    ):
        self.connection = connection
        self.repository = DatasetRepository(connection)
        self.ingredients = IngredientRepository(connection)
        self.dosage_rules = DosageRuleRepository(connection)
        self.interaction_rules = InteractionRuleRepository(connection)
        self.rxnorm = rxnorm or RxNormClient()
        self.openfda = openfda or OpenFDAClient()
        self.ddi_corpus = ddi_corpus or DDICorpusClient()

    def seed(self, ddi_sample_size: int = DEFAULT_DDI_SAMPLE_SIZE) -> SeedSummary:
        with self.connection:
            self.repository.upsert_sources(DATASET_SOURCES)
            counts = self._seed_medications_and_labels(_literature_drug_names())
            high_priority_count = self._seed_interaction_records(
                as_interaction_records()
            )
            ddi_corpus_count = self._seed_ddi_corpus_sample(ddi_sample_size)
            AuditRepository(self.connection).record(
                "seed_datasets",
                entity_type="dataset_import",
            )
        get_logger().info("Dataset seed completed.")
        return SeedSummary(
            dataset_sources=len(DATASET_SOURCES),
            processed_drugs=counts.processed_drugs,
            medications=counts.medications,
            dosage_rules=counts.dosage_rules,
            high_priority_rules=high_priority_count,
            ddi_corpus_rules=ddi_corpus_count,
            failed_label_lookups=counts.failed_label_lookups,
        )

    def _seed_medications_and_labels(self, drug_names: list[str]) -> MedicationSeedCounts:
        counts = MedicationSeedCounts()
        for name in drug_names:
            ingredient_id = self._ensure_ingredient(name)
            counts.processed_drugs += 1
            counts.medications += self._store_medications(name, ingredient_id)
            try:
                if self._store_label_dosage_rule(name, ingredient_id):
                    counts.dosage_rules += 1
            except ExternalSourceError as error:
                get_logger().warning("Label lookup failed for %s: %s", name, error)
                counts.failed_label_lookups += 1
        return counts

    def _store_medications(self, name: str, ingredient_id: int) -> int:
        drugs = self.rxnorm.search_drugs(name, limit=DRUG_SEARCH_LIMIT)
        identity = self.rxnorm.resolve_ingredient(name)
        return self.repository.store_search_results(
            generic_name=name,
            ingredient_id=ingredient_id,
            drugs=drugs,
            fallback_name=identity.name,
            fallback_rxcui=identity.rxcui,
        )

    def _store_label_dosage_rule(self, name: str, ingredient_id: int) -> bool:
        summary = self.openfda.lookup_label(name)
        if summary is None:
            return False

        self.repository.apply_label_form(ingredient_id, summary)
        if self.dosage_rules.has_rule_from_source(ingredient_id, summary.source_url):
            return False
        self.dosage_rules.insert_rule(
            ingredient_id=ingredient_id,
            formulation=summary.dosage_form,
            route=summary.route,
            population_scope=summary.dosage_text,
            min_value=None,
            max_value=None,
            unit=None,
            source_url=summary.source_url,
            reviewed_by=LABEL_IMPORT_REVIEWER,
            review_date=None,
        )
        return True

    def _seed_interaction_records(self, records: list[InteractionRecord]) -> int:
        inserted = 0
        for record in records:
            if self._store_interaction(record):
                inserted += 1
        return inserted

    def _seed_ddi_corpus_sample(self, sample_size: int) -> int:
        fetch_length = max(sample_size * 2, MIN_DDI_FETCH_LENGTH)
        rows = self.ddi_corpus.fetch_interaction_rows(length=fetch_length)
        inserted = 0
        for row in rows:
            if inserted >= sample_size:
                break
            record = to_interaction_record(row)
            if record is None:
                continue
            if self._store_interaction(record):
                inserted += 1
        return inserted

    def _store_interaction(self, record: InteractionRecord) -> bool:
        ingredient_a_id = self._ensure_ingredient(record.drug_a)
        ingredient_b_id = self._ensure_ingredient(record.drug_b)
        return self.interaction_rules.insert_inactive_rule_if_missing(
            ingredient_a_id, ingredient_b_id, record
        )

    def _ensure_ingredient(self, name: str) -> int:
        existing = self.ingredients.find_by_name(name.strip())
        if existing is not None:
            return existing.ingredient_id

        identity = self.rxnorm.resolve_ingredient(name.strip())
        return self.ingredients.ensure(identity.name, identity.rxcui)


def seed_datasets(
    connection: sqlite3.Connection,
    ddi_sample_size: int = DEFAULT_DDI_SAMPLE_SIZE,
) -> SeedSummary:
    return DatasetSeeder(connection).seed(ddi_sample_size)


def _literature_drug_names() -> list[str]:
    records = as_interaction_records()
    names = {record.drug_a for record in records} | {record.drug_b for record in records}
    return sorted(names)
