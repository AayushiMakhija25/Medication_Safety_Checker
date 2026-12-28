"""Console actions for patient registration, profiles, and selection."""

from __future__ import annotations

from getpass import getpass

from src.cli.prompts import prompt_optional, prompt_user, reported_errors
from src.models.patient import Patient
from src.services.patient_service import PatientService


def print_patient(patient: Patient) -> None:
    print(f"Patient ID: {patient.patient_id}")
    print(f"Name: {patient.full_name}")
    print(f"Date of birth: {patient.date_of_birth or 'not provided'}")
    print(f"Age: {patient.age if patient.age is not None else 'not provided'}")
    print(f"Sex: {patient.sex or 'not provided'}")


def register_patient(patients: PatientService) -> None:
    with reported_errors("Registration failed: "):
        patient, user = patients.register_patient(
            full_name=prompt_user("Full name: "),
            username=prompt_user("Username: "),
            password=getpass("Password: "),
            date_of_birth=prompt_optional("Date of birth (YYYY-MM-DD, optional): "),
            age=prompt_optional("Age (required if date of birth is blank): "),
            sex=prompt_optional("Sex (female/male/other/unspecified, optional): "),
        )
        print(
            f"Patient registered. Unique Patient ID: {patient.patient_id} "
            f"(username={user.username})"
        )


def search_patient(patients: PatientService) -> None:
    with reported_errors():
        print_patient(patients.search_patient(prompt_user("Patient ID: ")))


def update_own_profile(patients: PatientService) -> None:
    _update_profile(patients, patients.own_patient_id())


def update_searched_patient(patients: PatientService) -> None:
    _update_profile(patients, prompt_user("Patient ID: "))


def select_own_profile(patients: PatientService) -> None:
    _print_selection(patients.select_own_profile())


def select_patient(patients: PatientService) -> None:
    with reported_errors():
        _print_selection(
            patients.select_patient_for_screening(prompt_user("Patient ID: "))
        )


def _update_profile(patients: PatientService, patient_id: int | str) -> None:
    with reported_errors("Update failed: "):
        updated = patients.update_patient(
            patient_id,
            full_name=prompt_optional("Full name (leave blank to keep current): "),
            date_of_birth=prompt_optional("Date of birth YYYY-MM-DD (blank to keep): "),
            age=prompt_optional("Age (blank to keep): "),
            sex=prompt_optional("Sex (blank to keep): "),
        )
        print("Profile updated. Patient ID unchanged.")
        print_patient(updated)


def _print_selection(patient: Patient) -> None:
    print(f"Selected Patient ID {patient.patient_id} for screening.")
