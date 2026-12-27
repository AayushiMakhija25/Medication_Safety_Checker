"""Interaction subset import, validation, review, and activation."""

from __future__ import annotations

from typing import Optional

from src.data.ddi_corpus_client import DDICorpusClient
from src.data.high_priority_ddi import as_interaction_records
from src.data.models import CorpusInteraction
from src.data.sources import (
    DATASET_VERSION,
    DDI_CORPUS_SOURCE_NAME,
    DDI_CORPUS_SOURCE_URL,
)
from src.database.audit_repository import AuditRepository
from src.database.dataset_repository import DatasetRepository
from src.database.import_repository import ImportRepository
from src.exceptions import ImportValidationError, StagingRecordNotFoundError
from src.models.import_staging import (
    ActivatedRuleSummary,
    InteractionImportCounts,
    InteractionReferenceInput,
    InteractionStagingRecord,
    RuleValidationCounts,
)
from src.services.auth_service import AuthService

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


class InteractionImportService:
    def __init__(
        self,
        auth_service: AuthService,
        ddi_corpus: Optional[DDICorpusClient] = None,
    ):
        self.auth_service = auth_service
        self.connection = auth_service.connection
        self.imports = ImportRepository(self.connection)
        self.catalog = DatasetRepository(self.connection)
        self.audit_logs = AuditRepository(self.connection)
        self.ddi_corpus = ddi_corpus or DDICorpusClient()

    def import_subset(
        self, records: list[InteractionReferenceInput]
    ) -> InteractionImportCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        counts = InteractionImportCounts()
        for record in records:
            staged = self._stage_record(record)
            self.imports.insert_interaction_staging(staged)
            counts.staged += 1
            if staged.validation_status == "invalid":
                counts.invalid += 1
        self._audit("import_interaction_subset")
        self.connection.commit()
        return counts

    def import_high_priority_subset(self) -> InteractionImportCounts:
        records = [
            InteractionReferenceInput(
                ingredient_a_name=item.drug_a,
                ingredient_b_name=item.drug_b,
                relation=item.relation,
                description=item.description,
                severity_if_sourced=item.severity_if_sourced,
                source_name=item.source_name,
                source_url=item.source_url,
                source_record_id=item.source_record_id,
                version=item.version,
            )
            for item in as_interaction_records()
        ]
        return self.import_subset(records)

    def import_ddi_corpus_subset(
        self, sample_size: int = DEFAULT_DDI_SUBSET_SIZE
    ) -> InteractionImportCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        fetch_length = max(sample_size * 2, 20)
        rows = self.ddi_corpus.fetch_interaction_rows(length=fetch_length)
        records = []
        for row in rows:
            if len(records) >= sample_size:
                break
            converted = _corpus_row_to_input(row)
            if converted is None:
                continue
            records.append(converted)
        return self.import_subset(records)

    def validate_staged_rules(self) -> RuleValidationCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        counts = RuleValidationCounts()
        for record in self.imports.list_interaction_staging():
            if record.review_status == "activated":
                continue
            validated = self._validate_record(record)
            self.imports.update_interaction_validation(validated)
            if validated.validation_status == "valid":
                counts.valid += 1
            else:
                counts.invalid += 1
        self._audit("validate_staged_rules")
        self.connection.commit()
        return counts

    def list_staged_rules(self) -> list[InteractionStagingRecord]:
        self.auth_service.enforce_role_access("activate_rules")
        return self.imports.list_interaction_staging()

    def review_staged_rule(self, staging_id: int | str) -> InteractionStagingRecord:
        self.auth_service.enforce_role_access("activate_rules")
        record = self._require_staging(staging_id)
        if record.validation_status != "valid":
            raise ImportValidationError("Only validated rules can be reviewed.")
        self.imports.mark_interaction_reviewed(record.staging_id)
        self._audit("review_interaction_rule", record.staging_id)
        self.connection.commit()
        return self._require_staging(record.staging_id)

    def activate_rule(self, staging_id: int | str) -> InteractionStagingRecord:
        self.auth_service.enforce_role_access("activate_rules")
        record = self._require_staging(staging_id)
        if record.validation_status != "valid":
            raise ImportValidationError("Only validated rules can be activated.")
        if record.review_status not in {"reviewed", "activated"}:
            raise ImportValidationError("Rule must be reviewed before activation.")
        if record.activated_rule_id:
            return record

        existing_id = self.imports.find_active_rule_id(record)
        rule_id = existing_id or self.imports.insert_active_rule(record)
        self.imports.mark_interaction_activated(record.staging_id, rule_id)
        self._audit("activate_interaction_rule", record.staging_id)
        self.connection.commit()
        return self._require_staging(record.staging_id)

    def list_active_rules(self) -> list[ActivatedRuleSummary]:
        self.auth_service.enforce_role_access("activate_rules")
        return self.imports.list_active_rules()

    def _stage_record(
        self, record: InteractionReferenceInput
    ) -> InteractionStagingRecord:
        staged = InteractionStagingRecord(
            ingredient_a_name=_clean(record.ingredient_a_name),
            ingredient_b_name=_clean(record.ingredient_b_name),
            relation=(_clean(record.relation) or "").upper() or None,
            description=_clean(record.description),
            severity_if_sourced=_clean(record.severity_if_sourced),
            source_name=_clean(record.source_name),
            source_url=_clean(record.source_url),
            source_record_id=_clean(record.source_record_id),
            version=_clean(record.version),
            validation_status="pending",
            validation_message="Staged for validation.",
            review_status="staged",
        )
        missing = _missing_interaction_fields(staged)
        if missing:
            staged.validation_status = "invalid"
            staged.validation_message = f"Missing required fields: {', '.join(missing)}"
        return staged

    def _validate_record(
        self, record: InteractionStagingRecord
    ) -> InteractionStagingRecord:
        missing = _missing_interaction_fields(record)
        if missing:
            record.validation_status = "invalid"
            record.validation_message = f"Missing required fields: {', '.join(missing)}"
            return record
        if record.relation not in ALLOWED_RELATIONS:
            record.validation_status = "invalid"
            record.validation_message = "Relation is not in the allowed set."
            return record
        if record.ingredient_a_name.lower() == record.ingredient_b_name.lower():
            record.validation_status = "invalid"
            record.validation_message = (
                "Interaction pair must contain two different ingredients."
            )
            return record

        record.ingredient_a_id = self._ensure_ingredient_id(record.ingredient_a_name)
        record.ingredient_b_id = self._ensure_ingredient_id(record.ingredient_b_name)
        record.validation_status = "valid"
        record.validation_message = "Rule structure is valid."
        return record

    def _ensure_ingredient_id(self, name: str) -> int:
        existing = self.catalog.find_ingredient_id_by_name(name)
        if existing is not None:
            return existing
        return self.catalog.insert_ingredient(name, None)

    def _require_staging(self, staging_id: int | str) -> InteractionStagingRecord:
        parsed = _parse_id(staging_id)
        record = self.imports.find_interaction_staging(parsed)
        if record is None:
            raise StagingRecordNotFoundError(
                f"No interaction staging record {parsed}."
            )
        return record

    def _audit(self, action: str, entity_id: Optional[int] = None) -> None:
        user = self.auth_service.session.current_user
        self.audit_logs.record(
            action,
            user_id=user.user_id if user else None,
            entity_type="dataset_import",
            entity_id=entity_id,
        )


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


def _corpus_row_to_input(row: CorpusInteraction) -> Optional[InteractionReferenceInput]:
    drug_a = (row.drug1 or "").strip()
    drug_b = (row.drug2 or "").strip()
    if not drug_a or not drug_b:
        return None
    return InteractionReferenceInput(
        ingredient_a_name=drug_a,
        ingredient_b_name=drug_b,
        relation=row.relation,
        description=row.sentence,
        severity_if_sourced=None,
        source_name=DDI_CORPUS_SOURCE_NAME,
        source_url=DDI_CORPUS_SOURCE_URL,
        source_record_id=row.pair_id,
        version=DATASET_VERSION,
    )


def _missing_interaction_fields(record: InteractionStagingRecord) -> list[str]:
    missing = []
    for field in REQUIRED_INTERACTION_FIELDS:
        value = getattr(record, field)
        if value is None or str(value).strip() == "":
            missing.append(field)
    return missing


def _clean(value) -> Optional[str]:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def _parse_id(value: int | str) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError) as error:
        raise ImportValidationError("Staging ID must be a whole number.") from error
    if parsed <= 0:
        raise ImportValidationError("Staging ID must be a positive number.")
    return parsed
