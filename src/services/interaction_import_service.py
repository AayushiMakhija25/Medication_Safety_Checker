"""Interaction subset import, validation, review, and activation."""

from __future__ import annotations

from typing import Optional

from src.data.ddi_corpus_client import DDICorpusClient, to_interaction_record
from src.data.high_priority_ddi import as_interaction_records
from src.data.models import InteractionRecord
from src.database.ingredient_repository import IngredientRepository
from src.database.interaction_rule_repository import InteractionRuleRepository
from src.database.interaction_staging_repository import InteractionStagingRepository
from src.exceptions import ImportValidationError, StagingRecordNotFoundError
from src.models.import_staging import (
    REVIEW_REVIEWED,
    STATUS_INVALID,
    ActivatedRuleSummary,
    InteractionImportCounts,
    InteractionReferenceInput,
    InteractionStagingRecord,
    RuleValidationCounts,
)
from src.services.auth_service import AuthService
from src.services.import_support import (
    ImportAudit,
    clean_text,
    missing_fields_message,
    parse_staging_id,
)

ALLOWED_RELATIONS = frozenset(
    {"MECHANISM", "EFFECT", "ADVISE", "INT", "CONTRAINDICATED"}
)
REQUIRED_INTERACTION_FIELDS = (
    "ingredient_a_name",
    "ingredient_b_name",
    "relation",
    "source_name",
    "source_record_id",
    "version",
)
DEFAULT_DDI_SUBSET_SIZE = 10
MIN_DDI_FETCH_LENGTH = 20


class InteractionImportService:
    def __init__(
        self,
        auth_service: AuthService,
        ddi_corpus: Optional[DDICorpusClient] = None,
    ):
        self.auth_service = auth_service
        self.connection = auth_service.connection
        self.staging = InteractionStagingRepository(self.connection)
        self.rules = InteractionRuleRepository(self.connection)
        self.ingredients = IngredientRepository(self.connection)
        self.audit = ImportAudit(auth_service)
        self.ddi_corpus = ddi_corpus or DDICorpusClient()

    def import_subset(
        self, records: list[InteractionReferenceInput]
    ) -> InteractionImportCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        counts = InteractionImportCounts()
        with self.connection:
            for record in records:
                staged = _to_staging_record(record)
                self.staging.insert(staged)
                counts.staged += 1
                if staged.validation_status == STATUS_INVALID:
                    counts.invalid += 1
            self.audit.record("import_interaction_subset")
        return counts

    def import_high_priority_subset(self) -> InteractionImportCounts:
        return self.import_subset(
            [_to_reference_input(item) for item in as_interaction_records()]
        )

    def import_ddi_corpus_subset(
        self, sample_size: int = DEFAULT_DDI_SUBSET_SIZE
    ) -> InteractionImportCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        fetch_length = max(sample_size * 2, MIN_DDI_FETCH_LENGTH)
        rows = self.ddi_corpus.fetch_interaction_rows(length=fetch_length)
        converted = (to_interaction_record(row) for row in rows)
        records = [_to_reference_input(item) for item in converted if item]
        return self.import_subset(records[:sample_size])

    def validate_staged_rules(self) -> RuleValidationCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        counts = RuleValidationCounts()
        with self.connection:
            for record in self.staging.list_all():
                if record.is_activated:
                    continue
                self._validate(record)
                self.staging.update_validation(record)
                if record.is_valid:
                    counts.valid += 1
                else:
                    counts.invalid += 1
            self.audit.record("validate_staged_rules")
        return counts

    def list_staged_rules(self) -> list[InteractionStagingRecord]:
        self.auth_service.enforce_role_access("activate_rules")
        return self.staging.list_all()

    def review_staged_rule(self, staging_id: int | str) -> InteractionStagingRecord:
        self.auth_service.enforce_role_access("activate_rules")
        record = self._require_staging(staging_id)
        if not record.is_valid:
            raise ImportValidationError("Only validated rules can be reviewed.")
        if record.is_activated:
            raise ImportValidationError("Rule is already activated.")
        with self.connection:
            self.staging.mark_reviewed(record.staging_id)
            self.audit.record("review_interaction_rule", record.staging_id)
        return self._require_staging(record.staging_id)

    def activate_rule(self, staging_id: int | str) -> InteractionStagingRecord:
        self.auth_service.enforce_role_access("activate_rules")
        record = self._require_staging(staging_id)
        if not record.is_valid:
            raise ImportValidationError("Only validated rules can be activated.")
        if record.is_activated:
            return record
        if record.review_status != REVIEW_REVIEWED:
            raise ImportValidationError("Rule must be reviewed before activation.")

        with self.connection:
            rule_id = self.rules.find_active_rule_id(record) or (
                self.rules.insert_active_rule(record)
            )
            self.staging.mark_activated(record.staging_id, rule_id)
            self.audit.record("activate_interaction_rule", record.staging_id)
        return self._require_staging(record.staging_id)

    def list_active_rules(self) -> list[ActivatedRuleSummary]:
        self.auth_service.enforce_role_access("activate_rules")
        return self.rules.list_active_rules()

    def _validate(self, record: InteractionStagingRecord) -> None:
        problem = _rule_problem(record)
        if problem:
            record.mark_invalid(problem)
            return
        record.mark_valid(
            self.ingredients.ensure(record.ingredient_a_name, None),
            self.ingredients.ensure(record.ingredient_b_name, None),
        )

    def _require_staging(self, staging_id: int | str) -> InteractionStagingRecord:
        parsed = parse_staging_id(staging_id)
        record = self.staging.find_by_id(parsed)
        if record is None:
            raise StagingRecordNotFoundError(
                f"No interaction staging record {parsed}."
            )
        return record


def interaction_input_from_mapping(record: dict) -> InteractionReferenceInput:
    return InteractionReferenceInput(
        ingredient_a_name=record.get("ingredient_a_name") or record.get("drug_a"),
        ingredient_b_name=record.get("ingredient_b_name") or record.get("drug_b"),
        relation=record.get("relation"),
        description=record.get("description"),
        severity_if_sourced=record.get("severity_if_sourced"),
        source_name=record.get("source_name"),
        source_url=record.get("source_url"),
        source_record_id=record.get("source_record_id"),
        version=record.get("version"),
    )


def _to_reference_input(record: InteractionRecord) -> InteractionReferenceInput:
    return InteractionReferenceInput(
        ingredient_a_name=record.drug_a,
        ingredient_b_name=record.drug_b,
        relation=record.relation,
        description=record.description,
        severity_if_sourced=record.severity_if_sourced,
        source_name=record.source_name,
        source_url=record.source_url,
        source_record_id=record.source_record_id,
        version=record.version,
    )


def _to_staging_record(record: InteractionReferenceInput) -> InteractionStagingRecord:
    relation = clean_text(record.relation)
    staged = InteractionStagingRecord(
        ingredient_a_name=clean_text(record.ingredient_a_name),
        ingredient_b_name=clean_text(record.ingredient_b_name),
        relation=relation.upper() if relation else None,
        description=clean_text(record.description),
        severity_if_sourced=clean_text(record.severity_if_sourced),
        source_name=clean_text(record.source_name),
        source_url=clean_text(record.source_url),
        source_record_id=clean_text(record.source_record_id),
        version=clean_text(record.version),
    )
    missing = missing_fields_message(staged, REQUIRED_INTERACTION_FIELDS)
    if missing:
        staged.mark_invalid(missing)
    return staged


def _rule_problem(record: InteractionStagingRecord) -> Optional[str]:
    missing = missing_fields_message(record, REQUIRED_INTERACTION_FIELDS)
    if missing:
        return missing
    if record.relation not in ALLOWED_RELATIONS:
        return "Relation is not in the allowed set."
    if record.ingredient_a_name.lower() == record.ingredient_b_name.lower():
        return "Interaction pair must contain two different ingredients."
    return None
