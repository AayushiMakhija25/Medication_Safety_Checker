"""Console actions for medication management."""

from __future__ import annotations

from src.cli.prompts import prompt_user
from src.exceptions import MedicationNotFoundError, PatientNotFoundError, ValidationError
from src.models.patient_medication import PatientMedication
from src.services.medication_service import MedicationService


def print_medication(record: PatientMedication) -> None:
    mapping = record.ingredient_name or "unmapped"
    print(
        f"[{record.patient_medication_id}] {record.product_name} | "
        f"{record.dose_value} {record.dose_unit} | {record.frequency} | "
        f"{record.route} | {record.status} | ingredient: {mapping}"
    )


def print_medication_lists(medications: MedicationService, patient_id: int) -> None:
    active = medications.list_active_medications(patient_id)
    discontinued = medications.list_discontinued_medications(patient_id)
    print("\nActive medicines:")
    _print_records(active)
    print("Discontinued medicines:")
    _print_records(discontinued)


def add_medication(medications: MedicationService, patient_id: int) -> None:
    try:
        record = medications.add_medication(
            patient_id=patient_id,
            product_name=prompt_user("Product name: "),
            dose_value=prompt_user("Dose value: "),
            dose_unit=prompt_user("Dose unit: "),
            frequency=prompt_user("Frequency: "),
            route=prompt_user("Route: "),
            start_date=prompt_user("Start date (YYYY-MM-DD): "),
            end_date=prompt_user("End date (YYYY-MM-DD, optional): ") or None,
            prescriber=prompt_user("Prescriber: "),
            strength=prompt_user("Strength (optional): ") or None,
        )
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(f"Could not save medication: {error}")
        return

    print("Medication saved.")
    print_medication(record)
    if record.ingredient_id is None:
        print("Warning: product could not be mapped to an ingredient.")


def update_medication(medications: MedicationService) -> None:
    try:
        record = medications.update_medication(
            prompt_user("Medication record ID: "),
            product_name=prompt_user("Product name (blank to keep): ") or None,
            dose_value=prompt_user("Dose value (blank to keep): ") or None,
            dose_unit=prompt_user("Dose unit (blank to keep): ") or None,
            frequency=prompt_user("Frequency (blank to keep): ") or None,
            route=prompt_user("Route (blank to keep): ") or None,
            start_date=prompt_user("Start date (blank to keep): ") or None,
            end_date=prompt_user("End date (blank to keep): ") or None,
            prescriber=prompt_user("Prescriber (blank to keep): ") or None,
        )
    except (ValidationError, MedicationNotFoundError, PermissionError) as error:
        print(f"Could not update medication: {error}")
        return
    print("Medication updated. Record ID unchanged.")
    print_medication(record)


def discontinue_medication(medications: MedicationService) -> None:
    try:
        record = medications.discontinue_medication(
            prompt_user("Medication record ID: "),
            prompt_user("End date (YYYY-MM-DD, blank for today): ") or None,
        )
    except (ValidationError, MedicationNotFoundError, PermissionError) as error:
        print(f"Could not discontinue medication: {error}")
        return
    print("Medication discontinued and retained in history.")
    print_medication(record)


def _print_records(records: list[PatientMedication]) -> None:
    if not records:
        print("  (none)")
        return
    for record in records:
        print_medication(record)
