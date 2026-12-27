"""Console display for interaction screening."""

from __future__ import annotations

from src.cli.prompts import (
    resolve_own_patient_id,
    resolve_selected_or_searched_patient_id,
)
from src.cli.report_menu import print_stored_alert_ids
from src.exceptions import PatientNotFoundError, ValidationError
from src.models.interaction import InteractionCheckResult, InteractionFinding
from src.services.interaction_checker import InteractionChecker
from src.services.patient_service import PatientService


def run_own_interaction_check(
    patients: PatientService, checker: InteractionChecker
) -> None:
    _run_check(checker, resolve_own_patient_id(patients))


def run_selected_interaction_check(
    patients: PatientService, checker: InteractionChecker
) -> None:
    patient_id = resolve_selected_or_searched_patient_id(patients)
    if patient_id is None:
        return
    _run_check(checker, patient_id)


def print_interaction_result(result: InteractionCheckResult) -> None:
    print(f"\nPATIENT ID: {result.patient_id}")
    print(f"ACTIVE MEDICINES SCREENED: {result.active_medication_count}")
    print(f"INGREDIENT PAIRS CHECKED: {len(result.pairs)}")
    if result.analysis_id is not None:
        print(f"ANALYSIS ID: {result.analysis_id}")
    print_stored_alert_ids(result.stored_alerts)

    if result.unmapped_products:
        print("Unmapped products excluded from pair matching:")
        for product_name in result.unmapped_products:
            print(f"  - {product_name}")

    for finding in result.findings:
        _print_finding(finding)

    for unmatched in result.unmatched_pairs:
        print("[NO INTERACTION MATCH]")
        print(
            f"Pair: {unmatched.pair.ingredient_a_name} + "
            f"{unmatched.pair.ingredient_b_name}"
        )
        print(f"Reason: {unmatched.message}")

    if not result.findings and not result.unmatched_pairs:
        print("No ingredient pairs were available for interaction checking.")

    print(result.limitation_note)


def _run_check(checker: InteractionChecker, patient_id: int) -> None:
    try:
        result = checker.check_interactions(patient_id)
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return
    print_interaction_result(result)


def _print_finding(finding: InteractionFinding) -> None:
    print("[INTERACTION MATCH]")
    print(f"Medicines: {' + '.join(finding.product_names)}")
    print(
        f"Ingredients: {finding.pair.ingredient_a_name} + "
        f"{finding.pair.ingredient_b_name}"
    )
    print(f"Rule ID: {finding.rule_id}")
    print(f"Relation: {finding.relation}")
    print(
        "Reason: "
        f"{finding.description or 'Matching interaction record found in imported rule set.'}"
    )
    print(f"Source: {finding.source_name or 'not supplied'}")
    print(f"Source record: {finding.source_record_id or 'not supplied'}")
    print(f"Source URL: {finding.source_url or 'not supplied'}")
    print(f"Dataset version: {finding.dataset_version or 'not supplied'}")
    print(f"Review status: {finding.review_status or 'not supplied'}")
    print(f"Severity: {finding.severity_label}")
