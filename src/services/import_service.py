"""Facade for medication reference import and interaction rule catalogue."""

from __future__ import annotations

from typing import Optional

from src.data.ddi_corpus_client import DDICorpusClient
from src.data.rxnorm_client import RxNormClient
from src.models.import_staging import (
    ActivatedRuleSummary,
    InteractionImportCounts,
    InteractionStagingRecord,
    MedicationImportCounts,
    MedicationStagingRecord,
    RuleValidationCounts,
)
from src.services.auth_service import AuthService
from src.services.interaction_import_service import (
    DEFAULT_DDI_SUBSET_SIZE,
    InteractionImportService,
    interaction_input_from_mapping,
)
from src.services.medication_import_service import (
    MedicationImportService,
    medication_input_from_mapping,
)


class ImportService:
    def __init__(
        self,
        auth_service: AuthService,
        rxnorm: Optional[RxNormClient] = None,
        ddi_corpus: Optional[DDICorpusClient] = None,
    ):
        self.medications = MedicationImportService(auth_service, rxnorm=rxnorm)
        self.interactions = InteractionImportService(
            auth_service, ddi_corpus=ddi_corpus
        )

    def import_medication_references(
        self, records: list[dict]
    ) -> MedicationImportCounts:
        inputs = [medication_input_from_mapping(record) for record in records]
        return self.medications.import_references(inputs)

    def import_sample_medication_references(self) -> MedicationImportCounts:
        return self.medications.import_sample_references()

    def list_unresolved_mappings(self) -> list[MedicationStagingRecord]:
        return self.medications.list_unresolved_mappings()

    def approve_mapping(
        self,
        staging_id: int | str,
        *,
        ingredient_name: str,
        rxcui: Optional[str] = None,
    ) -> MedicationStagingRecord:
        return self.medications.approve_mapping(
            staging_id, ingredient_name=ingredient_name, rxcui=rxcui
        )

    def leave_mapping_unresolved(
        self, staging_id: int | str
    ) -> MedicationStagingRecord:
        return self.medications.leave_mapping_unresolved(staging_id)

    def import_interaction_subset(
        self, records: list[dict]
    ) -> InteractionImportCounts:
        inputs = [interaction_input_from_mapping(record) for record in records]
        return self.interactions.import_subset(inputs)

    def import_high_priority_subset(self) -> InteractionImportCounts:
        return self.interactions.import_high_priority_subset()

    def import_ddi_corpus_subset(
        self, sample_size: int = DEFAULT_DDI_SUBSET_SIZE
    ) -> InteractionImportCounts:
        return self.interactions.import_ddi_corpus_subset(sample_size)

    def validate_staged_rules(self) -> RuleValidationCounts:
        return self.interactions.validate_staged_rules()

    def list_staged_rules(self) -> list[InteractionStagingRecord]:
        return self.interactions.list_staged_rules()

    def review_staged_rule(self, staging_id: int | str) -> InteractionStagingRecord:
        return self.interactions.review_staged_rule(staging_id)

    def activate_rule(self, staging_id: int | str) -> InteractionStagingRecord:
        return self.interactions.activate_rule(staging_id)

    def list_active_rules(self) -> list[ActivatedRuleSummary]:
        return self.interactions.list_active_rules()
