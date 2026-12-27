"""Drug-drug interaction checking against activated rules."""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

from src.data.sources import DATASET_VERSION
from src.database.analysis_repository import AnalysisRepository
from src.database.interaction_rule_repository import InteractionRuleRepository
from src.database.medication_repository import MedicationRepository
from src.models.interaction import (
    NO_MATCH_MESSAGE,
    ActivatedInteractionRule,
    IngredientPair,
    InteractionCheckResult,
    InteractionFinding,
    PairCheckResult,
)
from src.models.patient_medication import PatientMedication
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.services.screening_access import ScreeningAccess


class InteractionChecker:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.auth_service = auth_service
        self.patient_service = patient_service
        self.connection = auth_service.connection
        self.medications = MedicationRepository(self.connection)
        self.rules = InteractionRuleRepository(self.connection)
        self.analyses = AnalysisRepository(self.connection)
        self.access = ScreeningAccess(auth_service, patient_service)

    def build_active_ingredient_pairs(
        self, patient_id: Optional[int | str] = None
    ) -> list[IngredientPair]:
        records = self._active_mapped_medications(
            self.access.resolve_patient_id(patient_id)
        )
        return _unique_pairs(_ingredients_by_id(records))

    def evaluate_interactions(
        self, patient_id: Optional[int | str] = None
    ) -> InteractionCheckResult:
        resolved_id = self.access.resolve_patient_id(patient_id)
        active_records = self.medications.list_active_for_patient(resolved_id)
        mapped_records = [record for record in active_records if record.ingredient_id]
        unmapped_products = [
            record.product_name
            for record in active_records
            if record.ingredient_id is None
        ]
        ingredients = _ingredients_by_id(mapped_records)
        pairs = _unique_pairs(ingredients)
        products_by_ingredient = _products_by_ingredient(mapped_records)

        findings: list[InteractionFinding] = []
        unmatched_pairs: list[PairCheckResult] = []
        seen_pairs: set[tuple[int, int]] = set()

        for pair in pairs:
            if pair.key in seen_pairs:
                continue
            seen_pairs.add(pair.key)
            rule = self.rules.find_active_rule_for_pair(
                pair.ingredient_a_id, pair.ingredient_b_id
            )
            if rule is None:
                unmatched_pairs.append(
                    PairCheckResult(pair=pair, matched=False, message=NO_MATCH_MESSAGE)
                )
                continue
            findings.append(
                _finding_from_rule(pair, rule, products_by_ingredient)
            )

        return InteractionCheckResult(
            patient_id=resolved_id,
            analysis_id=None,
            active_medication_count=len(active_records),
            pairs=pairs,
            findings=findings,
            unmatched_pairs=unmatched_pairs,
            unmapped_products=unmapped_products,
        )

    def check_interactions(
        self, patient_id: Optional[int | str] = None
    ) -> InteractionCheckResult:
        result = self.evaluate_interactions(patient_id)
        result.analysis_id = self._store_result(
            patient_id=result.patient_id,
            active_medication_count=result.active_medication_count,
            findings=result.findings,
        )
        result.stored_alerts = self.analyses.list_alerts_for_analysis(result.analysis_id)
        self.access.audit("run_interaction_check", result.patient_id)
        self.connection.commit()
        return result

    def _active_mapped_medications(self, patient_id: int) -> list[PatientMedication]:
        return [
            record
            for record in self.medications.list_active_for_patient(patient_id)
            if record.ingredient_id
        ]

    def _store_result(
        self,
        *,
        patient_id: int,
        active_medication_count: int,
        findings: list[InteractionFinding],
    ) -> int:
        versions = [
            finding.dataset_version for finding in findings if finding.dataset_version
        ]
        analysis_id = self.analyses.insert_analysis(
            patient_id=patient_id,
            active_medication_count=active_medication_count,
            alert_count=len(findings),
            dataset_version=versions[0] if versions else DATASET_VERSION,
        )
        for finding in findings:
            self.analyses.insert_interaction_alert(analysis_id, finding)
        return analysis_id


def _ingredients_by_id(
    records: list[PatientMedication],
) -> dict[int, str]:
    ingredients: dict[int, str] = {}
    for record in records:
        if record.ingredient_id is None:
            continue
        ingredients[record.ingredient_id] = (
            record.ingredient_name or record.generic_name or record.product_name
        )
    return ingredients


def _unique_pairs(ingredients: dict[int, str]) -> list[IngredientPair]:
    ingredient_ids = sorted(ingredients)
    pairs: list[IngredientPair] = []
    for index, left_id in enumerate(ingredient_ids):
        for right_id in ingredient_ids[index + 1 :]:
            pairs.append(
                IngredientPair(
                    ingredient_a_id=left_id,
                    ingredient_b_id=right_id,
                    ingredient_a_name=ingredients[left_id],
                    ingredient_b_name=ingredients[right_id],
                )
            )
    return pairs


def _products_by_ingredient(
    records: list[PatientMedication],
) -> dict[int, list[str]]:
    grouped: dict[int, list[str]] = defaultdict(list)
    for record in records:
        if record.ingredient_id is None:
            continue
        grouped[record.ingredient_id].append(record.product_name)
    return grouped


def _finding_from_rule(
    pair: IngredientPair,
    rule: ActivatedInteractionRule,
    products_by_ingredient: dict[int, list[str]],
) -> InteractionFinding:
    product_names = tuple(
        products_by_ingredient.get(pair.ingredient_a_id, [])
        + products_by_ingredient.get(pair.ingredient_b_id, [])
    )
    return InteractionFinding(
        pair=pair,
        product_names=product_names,
        rule_id=rule.rule_id,
        relation=rule.relation,
        description=rule.description,
        source_name=rule.source_name,
        source_url=rule.source_url,
        source_record_id=rule.source_record_id,
        dataset_version=rule.version,
        review_status=rule.review_status,
        severity_if_sourced=rule.severity_if_sourced,
    )
