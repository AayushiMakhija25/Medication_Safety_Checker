"""Dosage validation against explicit, source-backed rules."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from src.database.dosage_rule_repository import DosageRuleRepository
from src.database.medication_repository import MedicationRepository
from src.models.dosage import (
    INCOMPATIBLE_UNIT_MESSAGE,
    NO_MAPPING_MESSAGE,
    NO_RANGE_MESSAGE,
    NO_RULE_MESSAGE,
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
from src.services.screening_support import CheckRecorder
from src.utils.dose_units import convert_dose, units_are_compatible

AGE_SCOPES = frozenset({"adult", "pediatric"})
SEX_SCOPES = frozenset({"female", "male"})
RECOGNIZED_POPULATION_SCOPES = AGE_SCOPES | SEX_SCOPES
ADULT_MIN_AGE = 18


class RuleMatch(Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    MISSING_FACTOR = "missing_factor"


class DosageValidator:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.medications = MedicationRepository(auth_service.connection)
        self.rules = DosageRuleRepository(auth_service.connection)
        self.access = ScreeningAccess(auth_service, patient_service)
        self.recorder = CheckRecorder(self.access)

    def find_applicable_rule(
        self,
        record: PatientMedication,
        patient: Patient,
    ) -> Optional[DosageRule]:
        return _best_rule(self._matched_rules(record, patient))

    def evaluate_dosages(
        self, patient_id: Optional[int | str] = None
    ) -> DosageCheckResult:
        patient = self.access.resolve_patient(patient_id)
        active_records = self.medications.list_active_for_patient(patient.patient_id)
        return DosageCheckResult(
            patient_id=patient.patient_id,
            analysis_id=None,
            active_medication_count=len(active_records),
            items=[self._evaluate_record(record, patient) for record in active_records],
        )

    def check_dosages(
        self, patient_id: Optional[int | str] = None
    ) -> DosageCheckResult:
        result = self.evaluate_dosages(patient_id)
        self.recorder.store_dosages(result)
        return result

    def _evaluate_record(
        self, record: PatientMedication, patient: Patient
    ) -> DosageCheckItem:
        if record.ingredient_id is None:
            return _not_evaluated(record, NO_MAPPING_MESSAGE)

        matched = self._matched_rules(record, patient)
        rule = _best_rule(matched)
        if rule is None:
            return _not_evaluated(record, _no_rule_message(matched))
        if not rule.has_range:
            return _not_evaluated(record, NO_RANGE_MESSAGE, rule)
        if not units_are_compatible(record.dose_unit, rule.unit):
            return _not_evaluated(record, INCOMPATIBLE_UNIT_MESSAGE, rule)
        return _compare_dose(record, rule)

    def _matched_rules(
        self, record: PatientMedication, patient: Patient
    ) -> list[tuple[DosageRule, RuleMatch]]:
        if record.ingredient_id is None:
            return []
        return [
            (rule, _rule_match(rule, record, patient))
            for rule in self.rules.list_active_rules_for_ingredient(
                record.ingredient_id
            )
        ]


def _best_rule(matched: list[tuple[DosageRule, RuleMatch]]) -> Optional[DosageRule]:
    candidates = [rule for rule, match in matched if match is RuleMatch.MATCH]
    return max(candidates, key=_rule_priority, default=None)


def _no_rule_message(matched: list[tuple[DosageRule, RuleMatch]]) -> str:
    if any(match is RuleMatch.MISSING_FACTOR for _rule, match in matched):
        return NOT_EVALUATED_MESSAGE
    return NO_RULE_MESSAGE


def _rule_match(
    rule: DosageRule, record: PatientMedication, patient: Patient
) -> RuleMatch:
    matches = {
        _qualifier_match(rule.formulation, record.dosage_form),
        _qualifier_match(rule.route, record.route),
        _population_match(rule, patient),
    }
    if RuleMatch.MISMATCH in matches:
        return RuleMatch.MISMATCH
    if RuleMatch.MISSING_FACTOR in matches:
        return RuleMatch.MISSING_FACTOR
    return RuleMatch.MATCH


def _qualifier_match(
    rule_value: Optional[str], record_value: Optional[str]
) -> RuleMatch:
    expected = _clean(rule_value)
    if expected is None:
        return RuleMatch.MATCH
    actual = _clean(record_value)
    if actual is None:
        return RuleMatch.MISSING_FACTOR
    return _match_if(expected == actual)


def _population_match(rule: DosageRule, patient: Patient) -> RuleMatch:
    scope = _clean(rule.population_scope)
    if scope is None:
        return RuleMatch.MATCH
    if scope in AGE_SCOPES:
        if patient.age is None:
            return RuleMatch.MISSING_FACTOR
        is_adult = patient.age >= ADULT_MIN_AGE
        return _match_if(is_adult == (scope == "adult"))
    if scope in SEX_SCOPES:
        if not patient.sex:
            return RuleMatch.MISSING_FACTOR
        return _match_if(patient.sex == scope)
    # Label imports keep free-text dosing notes here and carry no numeric range.
    return RuleMatch.MISSING_FACTOR if rule.has_range else RuleMatch.MATCH


def _match_if(condition: bool) -> RuleMatch:
    return RuleMatch.MATCH if condition else RuleMatch.MISMATCH


def _rule_priority(rule: DosageRule) -> tuple[bool, int, int]:
    specificity = sum(
        (
            _clean(rule.formulation) is not None,
            _clean(rule.route) is not None,
            _clean(rule.population_scope) in RECOGNIZED_POPULATION_SCOPES,
        )
    )
    return (rule.has_range, specificity, -rule.dosage_rule_id)


def _compare_dose(record: PatientMedication, rule: DosageRule) -> DosageCheckItem:
    converted = convert_dose(record.dose_value, record.dose_unit, rule.unit)
    if rule.contains(converted):
        return DosageCheckItem(record, STATUS_PASS, PASS_MESSAGE, rule, converted)
    return DosageCheckItem(
        record, STATUS_OUT_OF_RANGE, OUT_OF_RANGE_MESSAGE, rule, converted
    )


def _not_evaluated(
    record: PatientMedication,
    message: str,
    rule: Optional[DosageRule] = None,
) -> DosageCheckItem:
    return DosageCheckItem(record, STATUS_NOT_EVALUATED, message, rule)


def _clean(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    return value.strip().lower() or None
