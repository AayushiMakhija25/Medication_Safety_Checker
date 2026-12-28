"""Shared console runner and display helpers for screening checks."""

from __future__ import annotations

from typing import Callable

from src.cli.prompts import reported_errors, resolve_selected_or_searched_patient_id
from src.models.safety_alert import SafetyAlert
from src.services.patient_service import PatientService


def run_own_check(
    patients: PatientService, check: Callable, show_result: Callable
) -> None:
    _run_check(patients.own_patient_id(), check, show_result)


def run_selected_check(
    patients: PatientService, check: Callable, show_result: Callable
) -> None:
    patient_id = resolve_selected_or_searched_patient_id(patients)
    if patient_id is None:
        return
    _run_check(patient_id, check, show_result)


def print_check_header(result) -> None:
    print(f"\nPATIENT ID: {result.patient_id}")
    print(f"ACTIVE MEDICINES SCREENED: {result.active_medication_count}")
    if result.analysis_id is not None:
        print(f"ANALYSIS ID: {result.analysis_id}")
    _print_stored_alert_ids(result.stored_alerts)


def print_unmapped_products(products: list[str], purpose: str) -> None:
    if not products:
        return
    print(f"Unmapped products excluded from {purpose}:")
    for product_name in products:
        print(f"  - {product_name}")


def _run_check(patient_id: int, check: Callable, show_result: Callable) -> None:
    with reported_errors():
        show_result(check(patient_id))


def _print_stored_alert_ids(alerts: list[SafetyAlert]) -> None:
    if not alerts:
        return
    print("Stored alert IDs:")
    for alert in alerts:
        print(f"  {alert.alert_id} ({alert.category})")
