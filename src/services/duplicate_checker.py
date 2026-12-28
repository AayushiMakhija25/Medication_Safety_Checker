"""Duplicate active-ingredient detection across product and brand names."""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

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
from src.services.screening_support import (
    CheckRecorder,
    mapped_records,
    unmapped_products,
)


class DuplicateChecker:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.medications = MedicationRepository(auth_service.connection)
        self.access = ScreeningAccess(auth_service, patient_service)
        self.recorder = CheckRecorder(self.access)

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
        return DuplicateCheckResult(
            patient_id=resolved_id,
            analysis_id=None,
            active_medication_count=len(active_records),
            groups=groups,
            findings=[
                DuplicateFinding(group) for group in groups if group.is_duplicated
            ],
            unmapped_products=unmapped_products(active_records),
        )

    def check_duplicates(
        self, patient_id: Optional[int | str] = None
    ) -> DuplicateCheckResult:
        result = self.evaluate_duplicates(patient_id)
        self.recorder.store_duplicates(result)
        return result


def _group_mapped_records(
    records: list[PatientMedication],
) -> list[IngredientGroup]:
    grouped: dict[int, list[PatientMedication]] = defaultdict(list)
    for record in mapped_records(records):
        grouped[record.ingredient_id].append(record)
    return [
        _to_group(ingredient_id, grouped[ingredient_id])
        for ingredient_id in sorted(grouped)
    ]


def _to_group(ingredient_id: int, records: list[PatientMedication]) -> IngredientGroup:
    first = records[0]
    return IngredientGroup(
        ingredient_id=ingredient_id,
        ingredient_name=first.ingredient_label,
        rxcui=first.ingredient_rxcui,
        records=tuple(records),
    )
