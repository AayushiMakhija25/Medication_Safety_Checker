"""Dosage validation against explicit, source-backed rules."""

from __future__ import annotations

from typing import Optional

from src.data.sources import DATASET_VERSION
from src.database.analysis_repository import AnalysisRepository
from src.database.dosage_rule_repository import DosageRuleRepository
from src.database.medication_repository import MedicationRepository
from src.models.dosage import (
    NOT_EVALUATED_MESSAGE,
    OUT_OF_RANGE_MESSAGE,
    PASS_MESSAGE,
    STATUS_NOT_EVALUATED,
    STATUS_OUT_OF_RANGE,
    STATUS_PASS,
    DosageCheckItem,
    DosageCheckResult,
    DosageRule,
)
from src.models.patient import Patient
from src.models.patient_medication import PatientMedication
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.services.screening_access import ScreeningAccess
from src.utils.dose_units import convert_dose, units_are_compatible

RECOGNIZED_POPULATION_SCOPES = frozenset({"adult", "pediatric", "female", "male"})
ADULT_MIN_AGE = 18


class DosageValidator:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.auth_service = auth_service
        self.patient_service = patient_service
        self.connection = auth_service.connection
        self.medications = MedicationRepository(self.connection)
        self.rules = DosageRuleRepository(self.connection)
        self.analyses = AnalysisRepository(self.connection)
        self.access = ScreeningAccess(auth_service, patient_service)

    def find_applicable_rule(
        self,
        record: PatientMedication,
        patient: Patient,
    ) -> Optional[DosageRule]:
        if record.ingredient_id is None:
            return None
        candidates = []
        for rule in self.rules.list_active_rules_for_ingredient(record.ingredient_id):
            match_state = _rule_match_state(rule, record, patient)
            if match_state == "match":
                candidates.append(rule)
        if not candidates:
            return None
        return max(candidates, key=_rule_specificity)

    def units_compatible(self, entered_unit: str, rule_unit: str) -> bool:
        return units_are_compatible(entered_unit, rule_unit)

    def convert_supported_dose(
        self, value: float, entered_unit: str, rule_unit: str
    ) -> float:
        return convert_dose(value, entered_unit, rule_unit)

    def evaluate_dosages(
        self, patient_id: Optional[int | str] = None
    ) -> DosageCheckResult:
        resolved_id = self.access.resolve_patient_id(patient_id)
        patient = self.patient_service.find_patient(resolved_id)
        active_records = self.medications.list_active_for_patient(resolved_id)
        items = [self._evaluate_record(record, patient) for record in active_records]
        return DosageCheckResult(
            patient_id=resolved_id,
            analysis_id=None,
            active_medication_count=len(active_records),
            items=items,
        )

    def check_dosages(
        self, patient_id: Optional[int | str] = None
    ) -> DosageCheckResult:
        result = self.evaluate_dosages(patient_id)
        result.analysis_id = self._store_result(
            patient_id=result.patient_id,
            active_medication_count=result.active_medication_count,
            findings=result.findings,
        )
        result.stored_alerts = self.analyses.list_alerts_for_analysis(result.analysis_id)
        self.access.audit("run_dosage_check", result.patient_id)
        self.connection.commit()
        return result

    def _evaluate_record(
        self, record: PatientMedication, patient: Patient
    ) -> DosageCheckItem:
        blocked = self._blocking_reason(record, patient)
        if blocked:
            return _not_evaluated(record, blocked)

        rule = self.find_applicable_rule(record, patient)
        if rule is None:
            return _not_evaluated(record, "No applicable reviewed dosage rule is configured.")
        if not rule.unit or (rule.min_value is None and rule.max_value is None):
            return _not_evaluated(
                record,
                "Applicable rule does not include a numeric range and unit.",
                rule,
            )
        if not units_are_compatible(record.dose_unit, rule.unit):
            return _not_evaluated(
                record,
                "Dose unit is incompatible with the configured rule unit.",
                rule,
            )

        converted = convert_dose(record.dose_value, record.dose_unit, rule.unit)
        if _within_range(converted, rule.min_value, rule.max_value):
            return _evaluated_item(record, rule, converted, STATUS_PASS, PASS_MESSAGE)
        return _evaluated_item(
            record, rule, converted, STATUS_OUT_OF_RANGE, OUT_OF_RANGE_MESSAGE
        )

    def _blocking_reason(
        self, record: PatientMedication, patient: Patient
    ) -> Optional[str]:
        if record.ingredient_id is None:
            return "Medication has no ingredient mapping."
        rules = self.rules.list_active_rules_for_ingredient(record.ingredient_id)
        if not rules:
            return "No applicable reviewed dosage rule is configured."
        missing_factor = False
        for rule in rules:
            state = _rule_match_state(rule, record, patient)
            if state == "missing_factor":
                missing_factor = True
        if missing_factor and self.find_applicable_rule(record, patient) is None:
            return NOT_EVALUATED_MESSAGE
        return None

    def _store_result(
        self,
        *,
        patient_id: int,
        active_medication_count: int,
        findings: list[DosageCheckItem],
    ) -> int:
        analysis_id = self.analyses.insert_analysis(
            patient_id=patient_id,
            active_medication_count=active_medication_count,
            alert_count=len(findings),
            dataset_version=DATASET_VERSION,
        )
        for finding in findings:
            self.analyses.insert_dosage_alert(analysis_id, finding)
        return analysis_id


def _rule_match_state(
    rule: DosageRule, record: PatientMedication, patient: Patient
) -> str:
    formulation_state = _qualifier_state(rule.formulation, record.dosage_form)
    if formulation_state != "match":
        return formulation_state
    route_state = _qualifier_state(rule.route, record.route)
    if route_state != "match":
        return route_state
    return _population_state(rule.population_scope, patient)


def _qualifier_state(rule_value: Optional[str], record_value: Optional[str]) -> str:
    if not _clean(rule_value):
        return "match"
    if not _clean(record_value):
        return "missing_factor"
    if _clean(rule_value) == _clean(record_value):
        return "match"
    return "mismatch"


def _population_state(scope: Optional[str], patient: Patient) -> str:
    token = _clean(scope)
    if not token or token not in RECOGNIZED_POPULATION_SCOPES:
        return "match"
    if token in {"adult", "pediatric"}:
        if patient.age is None:
            return "missing_factor"
        is_adult = patient.age >= ADULT_MIN_AGE
        if token == "adult":
            return "match" if is_adult else "mismatch"
        return "match" if not is_adult else "mismatch"
    if not patient.sex:
        return "missing_factor"
    return "match" if patient.sex == token else "mismatch"


def _rule_specificity(rule: DosageRule) -> tuple[int, int]:
    score = 0
    if _clean(rule.formulation):
        score += 1
    if _clean(rule.route):
        score += 1
    if _clean(rule.population_scope) in RECOGNIZED_POPULATION_SCOPES:
        score += 1
    return (score, -rule.dosage_rule_id)


def _within_range(
    value: float, min_value: Optional[float], max_value: Optional[float]
) -> bool:
    if min_value is not None and value < min_value:
        return False
    if max_value is not None and value > max_value:
        return False
    return True


def _not_evaluated(
    record: PatientMedication,
    message: str,
    rule: Optional[DosageRule] = None,
) -> DosageCheckItem:
    return DosageCheckItem(
        patient_medication_id=record.patient_medication_id,
        product_name=record.product_name,
        ingredient_id=record.ingredient_id,
        ingredient_name=record.ingredient_name,
        entered_dose=record.dose_value,
        entered_unit=record.dose_unit,
        status=STATUS_NOT_EVALUATED,
        message=message or NOT_EVALUATED_MESSAGE,
        rule_id=rule.dosage_rule_id if rule else None,
        source_url=rule.source_url if rule else None,
        reviewed_by=rule.reviewed_by if rule else None,
        review_date=rule.review_date if rule else None,
    )


def _evaluated_item(
    record: PatientMedication,
    rule: DosageRule,
    converted: float,
    status: str,
    message: str,
) -> DosageCheckItem:
    return DosageCheckItem(
        patient_medication_id=record.patient_medication_id,
        product_name=record.product_name,
        ingredient_id=record.ingredient_id,
        ingredient_name=record.ingredient_name,
        entered_dose=record.dose_value,
        entered_unit=record.dose_unit,
        status=status,
        message=message,
        rule_id=rule.dosage_rule_id,
        converted_dose=converted,
        rule_unit=rule.unit,
        min_value=rule.min_value,
        max_value=rule.max_value,
        source_url=rule.source_url,
        reviewed_by=rule.reviewed_by,
        review_date=rule.review_date,
    )


def _clean(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip().lower()
    return cleaned or None
