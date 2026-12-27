"""Shared console prompts and patient selection."""

from __future__ import annotations

from src.exceptions import PatientNotFoundError, ValidationError
from src.services.patient_service import PatientService


def prompt_user(label: str) -> str:
    return input(label).strip()


def resolve_own_patient_id(patients: PatientService) -> int:
    return patients.view_own_profile().patient_id


def resolve_selected_or_searched_patient_id(patients: PatientService) -> int | None:
    selected = patients.selected_patient()
    if selected:
        return selected.patient_id
    try:
        return patients.search_patient(prompt_user("Patient ID: ")).patient_id
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return None
