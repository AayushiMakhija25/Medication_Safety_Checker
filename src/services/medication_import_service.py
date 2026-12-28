"""Medication reference import and mapping review."""

from __future__ import annotations

import re
from typing import Optional

from src.data.rxnorm_client import RxNormClient
from src.data.sources import DATASET_VERSION, RXNORM_SOURCE_NAME
from src.database.dataset_repository import DatasetRepository
from src.database.ingredient_repository import IngredientRepository
from src.database.medication_staging_repository import MedicationStagingRepository
from src.exceptions import (
    ExternalSourceError,
    ImportValidationError,
    StagingRecordNotFoundError,
)
from src.models.import_staging import (
    STATUS_VALID,
    CandidateIngredient,
    MedicationImportCounts,
    MedicationReferenceInput,
    MedicationStagingRecord,
)
from src.services.auth_service import AuthService
from src.services.import_support import (
    ImportAudit,
    clean_text,
    missing_fields_message,
    parse_staging_id,
)
from src.services.ingredient_resolver import IngredientResolver
from src.utils.app_logging import get_logger

REQUIRED_MEDICATION_FIELDS = ("product_name", "source_name", "dataset_version")
RXCUI_PATTERN = re.compile(r"^\d+$")
INVALID_RXCUI_MESSAGE = "RxCUI must be a numeric identifier."

SAMPLE_MEDICATION_REFERENCES = [
    MedicationReferenceInput(
        product_name="Lipitor",
        generic_name="atorvastatin",
        ingredient_name="atorvastatin",
        rxcui="83367",
        source_name=RXNORM_SOURCE_NAME,
        source_record_id="lipitor-demo",
        dataset_version=DATASET_VERSION,
    ),
    MedicationReferenceInput(
        product_name="Glucophage",
        generic_name="metformin",
        ingredient_name="metformin",
        rxcui="6809",
        source_name=RXNORM_SOURCE_NAME,
        source_record_id="glucophage-demo",
        dataset_version=DATASET_VERSION,
    ),
]


class MedicationImportService:
    def __init__(
        self,
        auth_service: AuthService,
        rxnorm: Optional[RxNormClient] = None,
    ):
        self.auth_service = auth_service
        self.connection = auth_service.connection
        self.staging = MedicationStagingRepository(self.connection)
        self.catalog = DatasetRepository(self.connection)
        self.ingredients = IngredientRepository(self.connection)
        self.audit = ImportAudit(auth_service)
        self.rxnorm = rxnorm or RxNormClient()
        self.resolver = IngredientResolver(self.connection, self.rxnorm)

    def import_references(
        self, records: list[MedicationReferenceInput]
    ) -> MedicationImportCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        counts = MedicationImportCounts()
        with self.connection:
            for record in records:
                staged = self._stage_record(record)
                self.staging.insert(staged)
                counts.add(staged.mapping_status)
                if staged.mapping_status == STATUS_VALID:
                    self._accept_valid_medication(staged)
            self.audit.record("import_medication_references")
        return counts

    def import_sample_references(self) -> MedicationImportCounts:
        return self.import_references(SAMPLE_MEDICATION_REFERENCES)

    def list_unresolved_mappings(self) -> list[MedicationStagingRecord]:
        self.auth_service.enforce_role_access("review_mappings")
        return self.staging.list_needing_review()

    def approve_mapping(
        self,
        staging_id: int | str,
        *,
        ingredient_name: str,
        rxcui: Optional[str] = None,
    ) -> MedicationStagingRecord:
        record = self._require_reviewable(staging_id)
        approved_name = clean_text(ingredient_name)
        if approved_name is None:
            raise ImportValidationError("Approved ingredient name is required.")
        cleaned_rxcui = clean_text(rxcui)
        if _is_invalid_rxcui(cleaned_rxcui):
            raise ImportValidationError(INVALID_RXCUI_MESSAGE)

        record.approve(approved_name, cleaned_rxcui)
        with self.connection:
            self.staging.update_mapping(record)
            self._accept_valid_medication(record)
            self.audit.record("approve_mapping", record.staging_id)
        return record

    def leave_mapping_unresolved(
        self, staging_id: int | str
    ) -> MedicationStagingRecord:
        record = self._require_reviewable(staging_id)
        record.mark_unresolved("Left unresolved after review.")
        with self.connection:
            self.staging.update_mapping(record)
            self.audit.record("leave_mapping_unresolved", record.staging_id)
        return record

    def _stage_record(self, record: MedicationReferenceInput) -> MedicationStagingRecord:
        staged = _to_staging_record(record)
        problem = _structure_problem(staged)
        if problem:
            staged.mark_invalid(problem)
        elif staged.ingredient_name is None:
            self._map_record(staged)
        return staged

    def _map_record(self, staged: MedicationStagingRecord) -> None:
        if staged.rxcui:
            self._map_rxcui(staged)
            return
        local = self.resolver.find_local(staged.product_name)
        if local is not None:
            staged.map_to(local.name, local.rxcui)
            return
        self._map_from_rxnorm(staged)

    def _map_rxcui(self, staged: MedicationStagingRecord) -> None:
        known = self.ingredients.find_by_rxcui(staged.rxcui)
        if known is None:
            staged.mark_unresolved("No ingredient found for the supplied RxCUI.")
            return
        staged.map_to(known.name, known.rxcui)

    def _map_from_rxnorm(self, staged: MedicationStagingRecord) -> None:
        try:
            candidates = self.rxnorm.resolve_ingredient_candidates(staged.product_name)
        except ExternalSourceError as error:
            get_logger().warning(
                "Ingredient lookup failed for %s: %s", staged.product_name, error
            )
            staged.mark_unresolved("Ingredient lookup failed. Review is required.")
            return

        if len(candidates) == 1:
            staged.map_to(candidates[0].name, candidates[0].rxcui)
        elif candidates:
            staged.mark_ambiguous(
                [CandidateIngredient(item.name, item.rxcui) for item in candidates]
            )
        else:
            staged.mark_unresolved("No ingredient mapping found.")

    def _accept_valid_medication(self, record: MedicationStagingRecord) -> None:
        self.catalog.upsert_medication(
            product_name=record.product_name,
            generic_name=record.generic_name or record.ingredient_name,
            ingredient_id=self.ingredients.ensure(record.ingredient_name, record.rxcui),
            rxcui=record.rxcui,
        )

    def _require_reviewable(self, staging_id: int | str) -> MedicationStagingRecord:
        self.auth_service.enforce_role_access("review_mappings")
        parsed = parse_staging_id(staging_id)
        record = self.staging.find_by_id(parsed)
        if record is None:
            raise StagingRecordNotFoundError(
                f"No medication staging record {parsed}."
            )
        if not record.needs_review:
            raise ImportValidationError(
                "Only unresolved or ambiguous mappings can be reviewed."
            )
        return record


def medication_input_from_mapping(record: dict) -> MedicationReferenceInput:
    return MedicationReferenceInput(
        product_name=record.get("product_name"),
        generic_name=record.get("generic_name"),
        ingredient_name=record.get("ingredient_name"),
        rxcui=record.get("rxcui"),
        source_name=record.get("source_name"),
        source_record_id=record.get("source_record_id"),
        dataset_version=record.get("dataset_version"),
    )


def _to_staging_record(record: MedicationReferenceInput) -> MedicationStagingRecord:
    return MedicationStagingRecord(
        product_name=clean_text(record.product_name),
        generic_name=clean_text(record.generic_name),
        ingredient_name=clean_text(record.ingredient_name),
        rxcui=clean_text(record.rxcui),
        source_name=clean_text(record.source_name),
        source_record_id=clean_text(record.source_record_id),
        dataset_version=clean_text(record.dataset_version),
    )


def _structure_problem(staged: MedicationStagingRecord) -> Optional[str]:
    missing = missing_fields_message(staged, REQUIRED_MEDICATION_FIELDS)
    if missing:
        return missing
    if _is_invalid_rxcui(staged.rxcui):
        return INVALID_RXCUI_MESSAGE
    return None


def _is_invalid_rxcui(rxcui: Optional[str]) -> bool:
    return rxcui is not None and not RXCUI_PATTERN.fullmatch(rxcui)
