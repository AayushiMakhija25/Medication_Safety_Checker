"""Console menus for authentication and patient management."""

from __future__ import annotations

from getpass import getpass

from src.cli.app_context import AppServices
from src.cli.dosage_menu import run_own_dosage_check, run_selected_dosage_check
from src.cli.duplicate_menu import run_own_duplicate_check, run_selected_duplicate_check
from src.cli.import_menu import show_import_menu
from src.cli.interaction_menu import (
    run_own_interaction_check,
    run_selected_interaction_check,
)
from src.cli.medication_menu import (
    add_medication,
    discontinue_medication,
    print_medication_lists,
    update_medication,
)
from src.cli.prompts import (
    prompt_user,
    resolve_own_patient_id,
    resolve_selected_or_searched_patient_id,
)
from src.cli.report_menu import (
    record_review_note,
    review_alert,
    run_own_safety_analysis,
    run_selected_safety_analysis,
    view_audit_history,
    view_own_history,
    view_selected_history,
)
from src.exceptions import (
    AuthenticationError,
    DuplicatePatientError,
    PatientNotFoundError,
    ValidationError,
)
from src.models.patient import Patient
from src.services.patient_service import PatientService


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


def login_patient(app: AppServices) -> None:
    username = prompt_user("Patient username: ")
    password = getpass("Patient password: ")
    try:
        user = app.auth.authenticate_patient(username, password)
        profile = app.patients.view_own_profile()
    except (AuthenticationError, PatientNotFoundError, PermissionError) as error:
        print(f"Access denied: {error}")
        print("Session remains unauthenticated.")
        return

    print(f"Patient authenticated: {user.username}")
    print_patient(profile)
    show_patient_menu(app)


def login_doctor(app: AppServices) -> None:
    username = prompt_user("Doctor username: ")
    password = getpass("Doctor password: ")
    try:
        user = app.auth.authenticate_doctor(username, password)
    except AuthenticationError as error:
        print(f"Access denied: {error}")
        print("Session remains unauthenticated.")
        return

    print(f"Doctor authenticated: {user.username}")
    show_doctor_dashboard(app)


def show_patient_menu(app: AppServices) -> None:
    while app.auth.session.is_authenticated:
        print("\n========== PATIENT MENU ==========")
        print("1. View Profile")
        print("2. Update Profile")
        print("3. Select Profile for Screening")
        print("4. View Medication List")
        print("5. Add Medication")
        print("6. Update Medication")
        print("7. Run Safety Check")
        print("8. View Previous Safety Reports")
        print("9. Run Interaction Check")
        print("10. Run Duplicate Ingredient Check")
        print("11. Run Dosage Check")
        print("12. Logout")
        choice = prompt_user("Enter choice: ")
        if choice == "1":
            print_patient(app.patients.view_own_profile())
        elif choice == "2":
            update_own_profile(app.patients)
        elif choice == "3":
            select_own_profile(app.patients)
        elif choice == "4":
            _show_own_medications(app)
        elif choice == "5":
            add_medication(app.medications, resolve_own_patient_id(app.patients))
        elif choice == "6":
            update_medication(app.medications)
        elif choice == "7":
            run_own_safety_analysis(app.patients, app.analysis)
        elif choice == "8":
            view_own_history(app.patients, app.reports)
        elif choice == "9":
            run_own_interaction_check(app.patients, app.interactions)
        elif choice == "10":
            run_own_duplicate_check(app.patients, app.duplicates)
        elif choice == "11":
            run_own_dosage_check(app.patients, app.dosages)
        elif choice == "12":
            app.auth.logout()
            print("Session ended. You are logged out.")
            return
        else:
            print("Invalid option.")


def show_doctor_dashboard(app: AppServices) -> None:
    app.auth.enforce_role_access("view_dashboard")
    while app.auth.session.is_authenticated:
        selected = app.patients.selected_patient()
        print("\n========== DOCTOR DASHBOARD ==========")
        if selected:
            print(f"Selected patient: {selected.patient_id} ({selected.full_name})")
        print("1. Search Patient")
        print("2. View Patient Medication List")
        print("3. Add / Update Medication")
        print("4. Discontinue Medication")
        print("5. Update Patient Profile")
        print("6. Select Patient for Screening")
        print("7. Run Medication Safety Analysis")
        print("8. View Previous Safety Reports")
        print("9. Acknowledge an Alert")
        print("10. Record a Review Note")
        print("11. View Audit History")
        print("12. Run Interaction Check")
        print("13. Run Duplicate Ingredient Check")
        print("14. Run Dosage Check")
        print("15. Import References / Activate Rules")
        print("16. Logout")
        choice = prompt_user("Enter choice: ")
        if choice == "1":
            search_patient(app.patients)
        elif choice == "2":
            _show_selected_medications(app)
        elif choice == "3":
            _doctor_add_or_update(app)
        elif choice == "4":
            discontinue_medication(app.medications)
        elif choice == "5":
            update_searched_patient(app.patients)
        elif choice == "6":
            select_patient(app.patients)
        elif choice == "7":
            run_selected_safety_analysis(app.patients, app.analysis)
        elif choice == "8":
            view_selected_history(app.patients, app.reports)
        elif choice == "9":
            review_alert(app.reports)
        elif choice == "10":
            record_review_note(app.reports)
        elif choice == "11":
            view_audit_history(app.reports)
        elif choice == "12":
            run_selected_interaction_check(app.patients, app.interactions)
        elif choice == "13":
            run_selected_duplicate_check(app.patients, app.duplicates)
        elif choice == "14":
            run_selected_dosage_check(app.patients, app.dosages)
        elif choice == "15":
            show_import_menu(app.imports)
        elif choice == "16":
            app.auth.logout()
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


def run_app_menu(app: AppServices) -> None:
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
            register_patient(app.patients)
        elif choice == "2":
            login_patient(app)
        elif choice == "3":
            login_doctor(app)
        elif choice == "4":
            if app.auth.session.is_authenticated:
                app.auth.logout()
            print("Goodbye.")
            return
        else:
            print("Invalid option.")


def _show_own_medications(app: AppServices) -> None:
    try:
        print_medication_lists(
            app.medications, resolve_own_patient_id(app.patients)
        )
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)


def _show_selected_medications(app: AppServices) -> None:
    patient_id = resolve_selected_or_searched_patient_id(app.patients)
    if patient_id is None:
        return
    try:
        print_medication_lists(app.medications, patient_id)
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)


def _doctor_add_or_update(app: AppServices) -> None:
    print("1. Add Medication")
    print("2. Update Medication")
    choice = prompt_user("Enter choice: ")
    if choice == "1":
        patient_id = resolve_selected_or_searched_patient_id(app.patients)
        if patient_id is None:
            return
        add_medication(app.medications, patient_id)
    elif choice == "2":
        update_medication(app.medications)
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
