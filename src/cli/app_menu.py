"""Top-level console menus for login, patients, and doctors."""

from __future__ import annotations

from getpass import getpass

from src.cli.app_context import AppServices
from src.cli.check_runner import run_own_check, run_selected_check
from src.cli.dosage_menu import print_dosage_result
from src.cli.duplicate_menu import print_duplicate_result
from src.cli.import_menu import show_import_menu
from src.cli.interaction_menu import print_interaction_result
from src.cli.medication_menu import (
    add_medication,
    discontinue_medication,
    print_medication_lists,
    update_medication,
)
from src.cli.patient_menu import (
    print_patient,
    register_patient,
    search_patient,
    select_own_profile,
    select_patient,
    update_own_profile,
    update_searched_patient,
)
from src.cli.prompts import (
    MenuOption,
    prompt_user,
    resolve_selected_or_searched_patient_id,
    run_menu,
)
from src.cli.report_menu import (
    acknowledge_alert,
    print_screening_report,
    record_review_note,
    view_audit_history,
    view_own_history,
    view_selected_history,
)
from src.exceptions import AuthenticationError, PatientNotFoundError


def run_app_menu(app: AppServices) -> None:
    options = [
        MenuOption("Patient Registration", lambda: register_patient(app.patients)),
        MenuOption("Patient Login / View Profile", lambda: login_patient(app)),
        MenuOption("Doctor Login", lambda: login_doctor(app)),
    ]
    run_menu(options, "Exit", _print_app_header)
    if app.auth.session.is_authenticated:
        app.auth.logout()
    print("Goodbye.")


def login_patient(app: AppServices) -> None:
    username = prompt_user("Patient username: ")
    password = getpass("Patient password: ")
    try:
        user = app.auth.authenticate_patient(username, password)
        profile = app.patients.view_own_profile()
    except (AuthenticationError, PatientNotFoundError, PermissionError) as error:
        app.auth.session.clear()
        _print_access_denied(error)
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
        _print_access_denied(error)
        return

    print(f"Doctor authenticated: {user.username}")
    show_doctor_dashboard(app)


def show_patient_menu(app: AppServices) -> None:
    patients = app.patients
    options = [
        MenuOption("View Profile", lambda: print_patient(patients.view_own_profile())),
        MenuOption("Update Profile", lambda: update_own_profile(patients)),
        MenuOption(
            "Select Profile for Screening", lambda: select_own_profile(patients)
        ),
        MenuOption(
            "View Medication List",
            lambda: print_medication_lists(app.medications, patients.own_patient_id()),
        ),
        MenuOption(
            "Add Medication",
            lambda: add_medication(app.medications, patients.own_patient_id()),
        ),
        MenuOption("Update Medication", lambda: update_medication(app.medications)),
        MenuOption(
            "Run Safety Check",
            lambda: run_own_check(
                patients, app.analysis.run_safety_analysis, print_screening_report
            ),
        ),
        MenuOption(
            "View Previous Safety Reports",
            lambda: view_own_history(patients, app.reports),
        ),
        *_check_options(app, run_own_check),
    ]
    _run_session_menu(
        app, options, lambda: print("\n========== PATIENT MENU ==========")
    )


def show_doctor_dashboard(app: AppServices) -> None:
    app.auth.enforce_role_access("view_dashboard")
    patients = app.patients
    options = [
        MenuOption("Search Patient", lambda: search_patient(patients)),
        MenuOption(
            "View Patient Medication List", lambda: _show_selected_medications(app)
        ),
        MenuOption("Add / Update Medication", lambda: _doctor_add_or_update(app)),
        MenuOption(
            "Discontinue Medication", lambda: discontinue_medication(app.medications)
        ),
        MenuOption("Update Patient Profile", lambda: update_searched_patient(patients)),
        MenuOption("Select Patient for Screening", lambda: select_patient(patients)),
        MenuOption(
            "Run Medication Safety Analysis",
            lambda: run_selected_check(
                patients, app.analysis.run_safety_analysis, print_screening_report
            ),
        ),
        MenuOption(
            "View Previous Safety Reports",
            lambda: view_selected_history(patients, app.reports),
        ),
        MenuOption("Acknowledge an Alert", lambda: acknowledge_alert(app.reports)),
        MenuOption("Record a Review Note", lambda: record_review_note(app.reports)),
        MenuOption("View Audit History", lambda: view_audit_history(app.reports)),
        *_check_options(app, run_selected_check),
        MenuOption(
            "Import References / Activate Rules", lambda: show_import_menu(app.imports)
        ),
    ]
    _run_session_menu(app, options, lambda: _print_doctor_header(app))


def _check_options(app: AppServices, run_check) -> list[MenuOption]:
    checks = (
        (
            "Run Interaction Check",
            app.interactions.check_interactions,
            print_interaction_result,
        ),
        (
            "Run Duplicate Ingredient Check",
            app.duplicates.check_duplicates,
            print_duplicate_result,
        ),
        ("Run Dosage Check", app.dosages.check_dosages, print_dosage_result),
    )
    return [
        MenuOption(
            label,
            lambda check=check, show=show: run_check(app.patients, check, show),
        )
        for label, check, show in checks
    ]


def _run_session_menu(app: AppServices, options: list[MenuOption], show_header) -> None:
    run_menu(options, "Logout", show_header, lambda: app.auth.session.is_authenticated)
    if app.auth.session.is_authenticated:
        app.auth.logout()
        print("Session ended. You are logged out.")


def _print_app_header() -> None:
    print("\n========================================")
    print("MEDICATION SAFETY CHECKER")
    print("========================================")


def _print_doctor_header(app: AppServices) -> None:
    selected = app.patients.selected_patient()
    print("\n========== DOCTOR DASHBOARD ==========")
    if selected:
        print(f"Selected patient: {selected.patient_id} ({selected.full_name})")


def _print_access_denied(error: Exception) -> None:
    print(f"Access denied: {error}")
    print("Session remains unauthenticated.")


def _show_selected_medications(app: AppServices) -> None:
    patient_id = resolve_selected_or_searched_patient_id(app.patients)
    if patient_id is not None:
        print_medication_lists(app.medications, patient_id)


def _doctor_add_or_update(app: AppServices) -> None:
    print("1. Add Medication")
    print("2. Update Medication")
    choice = prompt_user("Enter choice: ")
    if choice == "1":
        patient_id = resolve_selected_or_searched_patient_id(app.patients)
        if patient_id is not None:
            add_medication(app.medications, patient_id)
    elif choice == "2":
        update_medication(app.medications)
    else:
        print("Invalid option.")
