"""Drug-drug interaction checking against activated rules."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Optional

from src.database.interaction_rule_repository import InteractionRuleRepository
from src.database.medication_repository import MedicationRepository
from src.models.interaction import (
    IngredientPair,
    InteractionCheckResult,
    InteractionFinding,
    UnmatchedPair,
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


class InteractionChecker:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.medications = MedicationRepository(auth_service.connection)
        self.rules = InteractionRuleRepository(auth_service.connection)
        self.access = ScreeningAccess(auth_service, patient_service)
        self.recorder = CheckRecorder(self.access)

    def build_active_ingredient_pairs(
        self, patient_id: Optional[int | str] = None
    ) -> list[IngredientPair]:
        records = self.medications.list_active_for_patient(
            self.access.resolve_patient_id(patient_id)
        )
        return _unique_pairs(mapped_records(records))

    def evaluate_interactions(
        self, patient_id: Optional[int | str] = None
    ) -> InteractionCheckResult:
        resolved_id = self.access.resolve_patient_id(patient_id)
        active_records = self.medications.list_active_for_patient(resolved_id)
        mapped = mapped_records(active_records)
        pairs = _unique_pairs(mapped)
        findings, unmatched = self._match_pairs(pairs, _products_by_ingredient(mapped))
        return InteractionCheckResult(
            patient_id=resolved_id,
            analysis_id=None,
            active_medication_count=len(active_records),
            pairs=pairs,
            findings=findings,
            unmatched_pairs=unmatched,
            unmapped_products=unmapped_products(active_records),
        )

    def check_interactions(
        self, patient_id: Optional[int | str] = None
    ) -> InteractionCheckResult:
        result = self.evaluate_interactions(patient_id)
        self.recorder.store_interactions(result)
        return result

    def _match_pairs(
        self, pairs: list[IngredientPair], products: dict[int, list[str]]
    ) -> tuple[list[InteractionFinding], list[UnmatchedPair]]:
        findings: list[InteractionFinding] = []
        unmatched: list[UnmatchedPair] = []
        for pair in pairs:
            rule = self.rules.find_active_rule_for_pair(
                pair.ingredient_a_id, pair.ingredient_b_id
            )
            if rule is None:
                unmatched.append(UnmatchedPair(pair))
                continue
            product_names = (
                products[pair.ingredient_a_id] + products[pair.ingredient_b_id]
            )
            findings.append(InteractionFinding(pair, tuple(product_names), rule))
        return findings, unmatched


def _unique_pairs(records: list[PatientMedication]) -> list[IngredientPair]:
    names = {record.ingredient_id: record.ingredient_label for record in records}
    return [
        IngredientPair(
            ingredient_a_id=left_id,
            ingredient_b_id=right_id,
            ingredient_a_name=names[left_id],
            ingredient_b_name=names[right_id],
        )
        for left_id, right_id in combinations(sorted(names), 2)
    ]


def _products_by_ingredient(records: list[PatientMedication]) -> dict[int, list[str]]:
    grouped: dict[int, list[str]] = defaultdict(list)
    for record in records:
        grouped[record.ingredient_id].append(record.product_name)
    return grouped
