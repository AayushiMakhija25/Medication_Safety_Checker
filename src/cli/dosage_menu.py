"""Console display for dosage-rule validation."""

from __future__ import annotations

from src.cli.prompts import (
    resolve_own_patient_id,
    resolve_selected_or_searched_patient_id,
)
from src.cli.report_menu import print_stored_alert_ids
from src.exceptions import PatientNotFoundError, ValidationError
from src.models.dosage import DosageCheckItem, DosageCheckResult
from src.services.dosage_validator import DosageValidator
from src.services.patient_service import PatientService


def run_own_dosage_check(
    patients: PatientService, validator: DosageValidator
) -> None:
    _run_check(validator, resolve_own_patient_id(patients))


def run_selected_dosage_check(
    patients: PatientService, validator: DosageValidator
) -> None:
    patient_id = resolve_selected_or_searched_patient_id(patients)
    if patient_id is None:
        return
    _run_check(validator, patient_id)


def print_dosage_result(result: DosageCheckResult) -> None:
    print(f"\nPATIENT ID: {result.patient_id}")
    print(f"ACTIVE MEDICINES SCREENED: {result.active_medication_count}")
    if result.analysis_id is not None:
        print(f"ANALYSIS ID: {result.analysis_id}")
    print_stored_alert_ids(result.stored_alerts)

    if not result.items:
        print("No active medicines to evaluate.")
    for item in result.items:
        _print_item(item)

    print(result.limitation_note)


def _run_check(validator: DosageValidator, patient_id: int) -> None:
    try:
        result = validator.check_dosages(patient_id)
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return
    print_dosage_result(result)


def _print_item(item: DosageCheckItem) -> None:
    print("[DOSE CHECK]")
    print(f"Product: {item.product_name}")
    print(f"Entered dose: {item.entered_dose} {item.entered_unit}")
    print(f"Result: {item.status}")
    print(f"Reason: {item.message}")
    if item.converted_dose is not None:
        print(f"Compared dose: {item.converted_dose} {item.rule_unit}")
    if item.rule_id is not None:
        print(f"Rule ID: {item.rule_id}")
    if item.source_url:
        print(f"Source: {item.source_url}")
    if item.review_date:
        print(f"Review date: {item.review_date}")
