"""Medication reference import and mapping review."""

from __future__ import annotations

import json
import re
from typing import Optional

from src.data.models import IngredientIdentity
from src.data.rxnorm_client import RxNormClient
from src.data.sources import DATASET_VERSION
from src.database.audit_repository import AuditRepository
from src.database.dataset_repository import DatasetRepository
from src.database.import_repository import ImportRepository
from src.database.medication_repository import MedicationRepository
from src.exceptions import (
    ExternalSourceError,
    ImportValidationError,
    StagingRecordNotFoundError,
)
from src.models.import_staging import (
    MedicationImportCounts,
    MedicationReferenceInput,
    MedicationStagingRecord,
)
from src.services.auth_service import AuthService

REQUIRED_MEDICATION_FIELDS = ("product_name", "source_name", "dataset_version")
RXCUI_PATTERN = re.compile(r"^\d+$")

SAMPLE_MEDICATION_REFERENCES = [
    MedicationReferenceInput(
        product_name="Lipitor",
        generic_name="atorvastatin",
        ingredient_name="atorvastatin",
        rxcui="83367",
        source_name="RxNorm – NLM",
        source_record_id="lipitor-demo",
        dataset_version=DATASET_VERSION,
    ),
    MedicationReferenceInput(
        product_name="Glucophage",
        generic_name="metformin",
        ingredient_name="metformin",
        rxcui="6809",
        source_name="RxNorm – NLM",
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
        self.imports = ImportRepository(self.connection)
        self.catalog = DatasetRepository(self.connection)
        self.medications = MedicationRepository(self.connection)
        self.audit_logs = AuditRepository(self.connection)
        self.rxnorm = rxnorm or RxNormClient()

    def import_references(
        self, records: list[MedicationReferenceInput]
    ) -> MedicationImportCounts:
        self.auth_service.enforce_role_access("import_reference_data")
        counts = MedicationImportCounts()
        for record in records:
            staged = self._stage_record(record)
            staged.staging_id = self.imports.insert_medication_staging(staged)
            counts.imported += 1
            _increment_mapping_count(counts, staged.mapping_status)
            if staged.mapping_status == "valid":
                self._accept_valid_medication(staged)
        self._audit("import_medication_references")
        self.connection.commit()
        return counts

    def import_sample_references(self) -> MedicationImportCounts:
        return self.import_references(SAMPLE_MEDICATION_REFERENCES)

    def list_unresolved_mappings(self) -> list[MedicationStagingRecord]:
        self.auth_service.enforce_role_access("review_mappings")
        return self.imports.list_unresolved_medication_staging()

    def approve_mapping(
        self,
        staging_id: int | str,
        *,
        ingredient_name: str,
        rxcui: Optional[str] = None,
    ) -> MedicationStagingRecord:
        self.auth_service.enforce_role_access("review_mappings")
        record = self._require_staging(staging_id)
        approved_name = (ingredient_name or "").strip()
        if not approved_name:
            raise ImportValidationError("Approved ingredient name is required.")
        cleaned_rxcui = _clean(rxcui)
        if cleaned_rxcui and not RXCUI_PATTERN.fullmatch(cleaned_rxcui):
            raise ImportValidationError("RxCUI must be a numeric identifier.")

        record.ingredient_name = approved_name
        record.rxcui = cleaned_rxcui
        record.mapping_status = "approved"
        record.validation_message = "Mapping approved after review."
        self.imports.update_medication_mapping(record)
        self._accept_valid_medication(record)
        self._audit("approve_mapping", record.staging_id)
        self.connection.commit()
        return self._require_staging(record.staging_id)

    def leave_mapping_unresolved(
        self, staging_id: int | str
    ) -> MedicationStagingRecord:
        self.auth_service.enforce_role_access("review_mappings")
        record = self._require_staging(staging_id)
        record.mapping_status = "unresolved"
        record.validation_message = "Left unresolved after review."
        self.imports.update_medication_mapping(record)
        self._audit("leave_mapping_unresolved", record.staging_id)
        self.connection.commit()
        return self._require_staging(record.staging_id)

    def _stage_record(
        self, record: MedicationReferenceInput
    ) -> MedicationStagingRecord:
        staged = MedicationStagingRecord(
            product_name=_clean(record.product_name),
            generic_name=_clean(record.generic_name),
            ingredient_name=_clean(record.ingredient_name),
            rxcui=_clean(record.rxcui),
            source_name=_clean(record.source_name),
            source_record_id=_clean(record.source_record_id),
            dataset_version=_clean(record.dataset_version),
            mapping_status="valid",
        )
        missing = _missing_medication_fields(staged)
        if missing:
            staged.mapping_status = "invalid"
            staged.validation_message = f"Missing required fields: {', '.join(missing)}"
            return staged
        if staged.rxcui and not RXCUI_PATTERN.fullmatch(staged.rxcui):
            staged.mapping_status = "invalid"
            staged.validation_message = "RxCUI must be a numeric identifier."
            return staged
        if staged.ingredient_name or staged.rxcui:
            return staged
        return self._map_product(staged)

    def _map_product(
        self, staged: MedicationStagingRecord
    ) -> MedicationStagingRecord:
        local = self._local_ingredient_for_product(staged.product_name or "")
        if local is not None:
            staged.ingredient_name = local.name
            staged.rxcui = local.rxcui
            return staged

        candidates = self._lookup_candidates(staged.product_name or "")
        if len(candidates) == 1:
            staged.ingredient_name = candidates[0].name
            staged.rxcui = candidates[0].rxcui
            return staged
        if len(candidates) > 1:
            staged.mapping_status = "ambiguous"
            staged.validation_message = "Multiple ingredient matches require review."
            staged.candidate_ingredients = json.dumps(
                [{"name": item.name, "rxcui": item.rxcui} for item in candidates]
            )
            return staged

        staged.mapping_status = "unresolved"
        staged.validation_message = "No ingredient mapping found."
        return staged

    def _accept_valid_medication(self, record: MedicationStagingRecord) -> None:
        ingredient_id = None
        if record.ingredient_name:
            ingredient_id = self.catalog.insert_ingredient(
                record.ingredient_name, record.rxcui
            )
        self.catalog.upsert_medication(
            product_name=record.product_name or "",
            generic_name=record.generic_name or record.ingredient_name,
            ingredient_id=ingredient_id,
            rxcui=record.rxcui,
        )

    def _local_ingredient_for_product(
        self, product_name: str
    ) -> Optional[IngredientIdentity]:
        catalog = self.medications.find_catalog_by_product_name(product_name)
        if catalog and catalog.ingredient_id:
            ingredient = self.medications.find_ingredient_by_id(catalog.ingredient_id)
            if ingredient:
                return IngredientIdentity(
                    name=ingredient.name, rxcui=ingredient.rxcui
                )
        local = self.medications.find_ingredient_by_name(product_name)
        if local:
            return IngredientIdentity(name=local.name, rxcui=local.rxcui)
        return None

    def _lookup_candidates(self, product_name: str) -> list[IngredientIdentity]:
        try:
            return self.rxnorm.resolve_ingredient_candidates(product_name)
        except ExternalSourceError:
            return []

    def _require_staging(self, staging_id: int | str) -> MedicationStagingRecord:
        parsed = _parse_id(staging_id)
        record = self.imports.find_medication_staging(parsed)
        if record is None:
            raise StagingRecordNotFoundError(
                f"No medication staging record {parsed}."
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


def _increment_mapping_count(counts: MedicationImportCounts, status: str) -> None:
    if status == "valid":
        counts.valid += 1
    elif status == "invalid":
        counts.invalid += 1
    elif status == "ambiguous":
        counts.ambiguous += 1
    elif status == "unresolved":
        counts.unresolved += 1


def _missing_medication_fields(record: MedicationStagingRecord) -> list[str]:
    missing = []
    for field in REQUIRED_MEDICATION_FIELDS:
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
