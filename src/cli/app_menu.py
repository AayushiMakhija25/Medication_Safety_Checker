"""Console menus for authentication and patient management."""

from __future__ import annotations

from getpass import getpass

from src.exceptions import (
    AuthenticationError,
    DuplicatePatientError,
    PatientNotFoundError,
    ValidationError,
)
from src.models.patient import Patient
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService


def prompt_user(label: str) -> str:
    return input(label).strip()


def print_patient(patient: Patient) -> None:
    print(f"Patient ID: {patient.patient_id}")
    print(f"Name: {patient.full_name}")
    print(f"Date of birth: {patient.date_of_birth or 'not provided'}")
    print(f"Age: {patient.age if patient.age is not None else 'not provided'}")
    print(f"Sex: {patient.sex or 'not provided'}")


def register_patient(patients: PatientService) -> None:
    try:
        patient, user = patients.register_patient(
            full_name=prompt_user("Full name: "),
            username=prompt_user("Username: "),
            password=getpass("Password: "),
            date_of_birth=prompt_user("Date of birth (YYYY-MM-DD, optional): ") or None,
            age=prompt_user("Age (required if date of birth is blank): ") or None,
            sex=prompt_user("Sex (female/male/other/unspecified, optional): ") or None,
        )
    except (ValidationError, DuplicatePatientError, AuthenticationError) as error:
        print(f"Registration failed: {error}")
        return

    print(
        f"Patient registered. Unique Patient ID: {patient.patient_id} "
        f"(username={user.username})"
    )


def login_patient(auth: AuthService, patients: PatientService) -> None:
    username = prompt_user("Patient username: ")
    password = getpass("Patient password: ")
    try:
        user = auth.authenticate_patient(username, password)
        profile = patients.view_own_profile()
    except (AuthenticationError, PatientNotFoundError, PermissionError) as error:
        print(f"Access denied: {error}")
        print("Session remains unauthenticated.")
        return

    print(f"Patient authenticated: {user.username}")
    print_patient(profile)
    show_patient_menu(auth, patients)


def login_doctor(auth: AuthService, patients: PatientService) -> None:
    username = prompt_user("Doctor username: ")
    password = getpass("Doctor password: ")
    try:
        user = auth.authenticate_doctor(username, password)
    except AuthenticationError as error:
        print(f"Access denied: {error}")
        print("Session remains unauthenticated.")
        return

    print(f"Doctor authenticated: {user.username}")
    show_doctor_dashboard(auth, patients)


def show_patient_menu(auth: AuthService, patients: PatientService) -> None:
    while auth.session.is_authenticated:
        print("\n========== PATIENT MENU ==========")
        print("1. View Profile")
        print("2. Update Profile")
        print("3. Select Profile for Screening")
        print("4. Logout")
        choice = prompt_user("Enter choice: ")
        if choice == "1":
            print_patient(patients.view_own_profile())
        elif choice == "2":
            update_own_profile(patients)
        elif choice == "3":
            select_own_profile(patients)
        elif choice == "4":
            auth.logout()
            print("Session ended. You are logged out.")
            return
        else:
            print("Invalid option.")


def show_doctor_dashboard(auth: AuthService, patients: PatientService) -> None:
    auth.enforce_role_access("view_dashboard")
    while auth.session.is_authenticated:
        selected = patients.selected_patient()
        print("\n========== DOCTOR DASHBOARD ==========")
        if selected:
            print(f"Selected patient: {selected.patient_id} ({selected.full_name})")
        print("1. Search Patient")
        print("2. View Patient Profile")
        print("3. Update Patient Profile")
        print("4. Select Patient for Screening")
        print("5. Logout")
        choice = prompt_user("Enter choice: ")
        if choice == "1":
            search_patient(patients)
        elif choice == "2":
            view_selected_or_searched_patient(patients)
        elif choice == "3":
            update_searched_patient(patients)
        elif choice == "4":
            select_patient(patients)
        elif choice == "5":
            auth.logout()
            print("Session ended. You are logged out.")
            return
        else:
            print("Invalid option.")


def search_patient(patients: PatientService) -> None:
    try:
        patient = patients.search_patient(prompt_user("Patient ID: "))
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return
    print_patient(patient)


def view_selected_or_searched_patient(patients: PatientService) -> None:
    selected = patients.selected_patient()
    patient_id = selected.patient_id if selected else prompt_user("Patient ID: ")
    try:
        print_patient(patients.search_patient(patient_id))
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)


def update_own_profile(patients: PatientService) -> None:
    profile = patients.view_own_profile()
    _update_profile(patients, profile.patient_id)


def update_searched_patient(patients: PatientService) -> None:
    _update_profile(patients, prompt_user("Patient ID: "))


def select_own_profile(patients: PatientService) -> None:
    profile = patients.view_own_profile()
    selected = patients.select_patient_for_screening(profile.patient_id)
    print(f"Selected Patient ID {selected.patient_id} for screening.")


def select_patient(patients: PatientService) -> None:
    try:
        selected = patients.select_patient_for_screening(prompt_user("Patient ID: "))
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return
    print(f"Selected Patient ID {selected.patient_id} for screening.")


def run_app_menu(auth: AuthService, patients: PatientService) -> None:
    while True:
        print("\n========================================")
        print("MEDICATION SAFETY CHECKER")
        print("========================================")
        print("1. Patient Registration")
        print("2. Patient Login / View Profile")
        print("3. Doctor Login")
        print("4. Exit")
        choice = prompt_user("Enter choice: ")
        if choice == "1":
            register_patient(patients)
        elif choice == "2":
            login_patient(auth, patients)
        elif choice == "3":
            login_doctor(auth, patients)
        elif choice == "4":
            if auth.session.is_authenticated:
                auth.logout()
            print("Goodbye.")
            return
        else:
            print("Invalid option.")


def _update_profile(patients: PatientService, patient_id: int | str) -> None:
    try:
        updated = patients.update_patient(
            patient_id,
            full_name=prompt_user("Full name (leave blank to keep current): ") or None,
            date_of_birth=prompt_user("Date of birth YYYY-MM-DD (blank to keep): ")
            or None,
            age=prompt_user("Age (blank to keep): ") or None,
            sex=prompt_user("Sex (blank to keep): ") or None,
        )
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(f"Update failed: {error}")
        return
    print("Profile updated. Patient ID unchanged.")
    print_patient(updated)
