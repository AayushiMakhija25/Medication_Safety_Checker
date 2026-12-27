"""Console display for duplicate ingredient screening."""

from __future__ import annotations

from src.cli.prompts import (
    resolve_own_patient_id,
    resolve_selected_or_searched_patient_id,
)
from src.cli.report_menu import print_stored_alert_ids
from src.exceptions import PatientNotFoundError, ValidationError
from src.models.duplicate import DuplicateCheckResult, DuplicateFinding, IngredientGroup
from src.services.duplicate_checker import DuplicateChecker
from src.services.patient_service import PatientService


def run_own_duplicate_check(
    patients: PatientService, checker: DuplicateChecker
) -> None:
    _run_check(checker, resolve_own_patient_id(patients))


def run_selected_duplicate_check(
    patients: PatientService, checker: DuplicateChecker
) -> None:
    patient_id = resolve_selected_or_searched_patient_id(patients)
    if patient_id is None:
        return
    _run_check(checker, patient_id)


def print_duplicate_result(result: DuplicateCheckResult) -> None:
    print(f"\nPATIENT ID: {result.patient_id}")
    print(f"ACTIVE MEDICINES SCREENED: {result.active_medication_count}")
    if result.analysis_id is not None:
        print(f"ANALYSIS ID: {result.analysis_id}")
    print_stored_alert_ids(result.stored_alerts)

    print("Ingredient groups:")
    if not result.groups:
        print("  (none)")
    for group in result.groups:
        _print_group(group)

    if result.unmapped_products:
        print("Unmapped products excluded from duplicate grouping:")
        for product_name in result.unmapped_products:
            print(f"  - {product_name}")

    if not result.findings:
        print("No duplicate active ingredients found.")
    for finding in result.findings:
        _print_finding(finding)

    print(result.limitation_note)


def _run_check(checker: DuplicateChecker, patient_id: int) -> None:
    try:
        result = checker.check_duplicates(patient_id)
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return
    print_duplicate_result(result)


def _print_group(group: IngredientGroup) -> None:
    identifier = group.rxcui or str(group.ingredient_id)
    print(
        f"  [{identifier}] {group.ingredient_name}: "
        f"{' + '.join(group.product_names)}"
    )


def _print_finding(finding: DuplicateFinding) -> None:
    print("[DUPLICATE INGREDIENT]")
    print(f"Products: {' + '.join(finding.product_names)}")
    identifier = finding.rxcui or str(finding.ingredient_id)
    print(f"Ingredient ID: {identifier}")
    print(f"Ingredient: {finding.ingredient_name}")
    print("Doses:")
    for record in finding.records:
        print(
            f"  - {record.product_name}: {record.dose_value} {record.dose_unit}"
        )
    print(f"Reason: {finding.reason}")
    print(f"Rule ID: {finding.rule_id}")
