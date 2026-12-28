"""Console actions for medication management."""

from __future__ import annotations

from src.cli.prompts import prompt_optional, prompt_user, reported_errors
from src.models.patient_medication import PatientMedication
from src.services.medication_service import MedicationService

UPDATE_FIELDS = (
    ("product_name", "Product name"),
    ("dose_value", "Dose value"),
    ("dose_unit", "Dose unit"),
    ("frequency", "Frequency"),
    ("route", "Route"),
    ("start_date", "Start date"),
    ("end_date", "End date"),
    ("prescriber", "Prescriber"),
)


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
    with reported_errors("Could not save medication: "):
        record = medications.add_medication(
            patient_id=patient_id, **_prompt_medication_details()
        )
        print("Medication saved.")
        print_medication(record)
        if record.ingredient_id is None:
            print("Warning: product could not be mapped to an ingredient.")


def update_medication(medications: MedicationService) -> None:
    with reported_errors("Could not update medication: "):
        record_id = prompt_user("Medication record ID: ")
        changes = {
            field: prompt_optional(f"{label} (blank to keep): ")
            for field, label in UPDATE_FIELDS
        }
        record = medications.update_medication(record_id, **changes)
        print("Medication updated. Record ID unchanged.")
        print_medication(record)


def discontinue_medication(medications: MedicationService) -> None:
    with reported_errors("Could not discontinue medication: "):
        record = medications.discontinue_medication(
            prompt_user("Medication record ID: "),
            prompt_optional("End date (YYYY-MM-DD, blank for today): "),
        )
        print("Medication discontinued and retained in history.")
        print_medication(record)


def _prompt_medication_details() -> dict[str, str | None]:
    return {
        "product_name": prompt_user("Product name: "),
        "dose_value": prompt_user("Dose value: "),
        "dose_unit": prompt_user("Dose unit: "),
        "frequency": prompt_user("Frequency: "),
        "route": prompt_user("Route: "),
        "start_date": prompt_user("Start date (YYYY-MM-DD): "),
        "end_date": prompt_optional("End date (YYYY-MM-DD, optional): "),
        "prescriber": prompt_user("Prescriber: "),
        "strength": prompt_optional("Strength (optional): "),
    }


def _print_records(records: list[PatientMedication]) -> None:
    if not records:
        print("  (none)")
        return
    for record in records:
        print_medication(record)
