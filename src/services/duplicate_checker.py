"""Duplicate active-ingredient detection across product and brand names."""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

from src.data.sources import DATASET_VERSION
from src.database.analysis_repository import AnalysisRepository
from src.database.medication_repository import MedicationRepository
from src.models.duplicate import (
    DuplicateCheckResult,
    DuplicateFinding,
    IngredientGroup,
)
from src.models.patient_medication import PatientMedication
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.services.screening_access import ScreeningAccess


class DuplicateChecker:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.auth_service = auth_service
        self.patient_service = patient_service
        self.connection = auth_service.connection
        self.medications = MedicationRepository(self.connection)
        self.analyses = AnalysisRepository(self.connection)
        self.access = ScreeningAccess(auth_service, patient_service)

    def group_active_medicines_by_ingredient(
        self, patient_id: Optional[int | str] = None
    ) -> list[IngredientGroup]:
        records = self.medications.list_active_for_patient(
            self.access.resolve_patient_id(patient_id)
        )
        return _group_mapped_records(records)

    def evaluate_duplicates(
        self, patient_id: Optional[int | str] = None
    ) -> DuplicateCheckResult:
        resolved_id = self.access.resolve_patient_id(patient_id)
        active_records = self.medications.list_active_for_patient(resolved_id)
        groups = _group_mapped_records(active_records)
        findings = [
            DuplicateFinding(
                ingredient_id=group.ingredient_id,
                ingredient_name=group.ingredient_name,
                rxcui=group.rxcui,
                records=group.records,
            )
            for group in groups
            if len(group.records) > 1
        ]
        unmapped_products = [
            record.product_name
            for record in active_records
            if record.ingredient_id is None
        ]
        return DuplicateCheckResult(
            patient_id=resolved_id,
            analysis_id=None,
            active_medication_count=len(active_records),
            groups=groups,
            findings=findings,
            unmapped_products=unmapped_products,
        )

    def check_duplicates(
        self, patient_id: Optional[int | str] = None
    ) -> DuplicateCheckResult:
        result = self.evaluate_duplicates(patient_id)
        result.analysis_id = self._store_result(
            patient_id=result.patient_id,
            active_medication_count=result.active_medication_count,
            findings=result.findings,
        )
        result.stored_alerts = self.analyses.list_alerts_for_analysis(result.analysis_id)
        self.access.audit("run_duplicate_check", result.patient_id)
        self.connection.commit()
        return result

    def _store_result(
        self,
        *,
        patient_id: int,
        active_medication_count: int,
        findings: list[DuplicateFinding],
    ) -> int:
        analysis_id = self.analyses.insert_analysis(
            patient_id=patient_id,
            active_medication_count=active_medication_count,
            alert_count=len(findings),
            dataset_version=DATASET_VERSION,
        )
        for finding in findings:
            self.analyses.insert_duplicate_alert(analysis_id, finding)
        return analysis_id


def _group_mapped_records(
    records: list[PatientMedication],
) -> list[IngredientGroup]:
    grouped: dict[int, list[PatientMedication]] = defaultdict(list)
    for record in records:
        if record.ingredient_id is None:
            continue
        grouped[record.ingredient_id].append(record)

    groups: list[IngredientGroup] = []
    for ingredient_id in sorted(grouped):
        ingredient_records = grouped[ingredient_id]
        first = ingredient_records[0]
        groups.append(
            IngredientGroup(
                ingredient_id=ingredient_id,
                ingredient_name=(
                    first.ingredient_name or first.generic_name or first.product_name
                ),
                rxcui=first.rxcui,
                records=tuple(ingredient_records),
            )
        )
    return groups
