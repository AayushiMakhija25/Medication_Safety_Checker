"""Interactive CLI for Module 1 authentication and user management."""

from __future__ import annotations

from getpass import getpass

from src.exceptions import AuthenticationError, ValidationError
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService

MENU_HANDLERS = {
    "1": "register_patient",
    "2": "authenticate_doctor",
    "3": "demo_invalid_login",
    "4": "show_role_actions",
    "5": "end_session",
}


def prompt_user(label: str) -> str:
    return input(label).strip()


def show_role_actions(auth: AuthService) -> None:
    actions = auth.permitted_actions()
    role = auth.session.current_user.role if auth.session.current_user else "none"
    print(f"\nRole-based actions for '{role}':")
    if not actions:
        print("  (none — unauthenticated)")
        return
    for action in actions:
        print(f"  - {action}")


def register_patient(auth: AuthService, patients: PatientService) -> None:
    del auth
    try:
        patient, user = patients.register_patient(
            full_name=prompt_user("Full name: "),
            username=prompt_user("Username: "),
            password=getpass("Password: "),
            date_of_birth=prompt_user("Date of birth (YYYY-MM-DD, optional): ") or None,
        )
    except (ValidationError, AuthenticationError) as error:
        print(f"Registration failed: {error}")
        return

    print(
        f"Patient registered. Unique Patient ID: {patient.patient_id} "
        f"(username={user.username})"
    )


def authenticate_doctor(auth: AuthService, patients: PatientService) -> None:
    del patients
    username = prompt_user("Doctor username: ")
    password = getpass("Doctor password: ")
    try:
        user = auth.authenticate_doctor(username, password)
    except AuthenticationError as error:
        print(f"Access denied: {error}")
        print("Session remains unauthenticated.")
        return

    print(f"Doctor authenticated: {user.username}")
    show_doctor_dashboard(auth)


def demo_invalid_login(auth: AuthService, patients: PatientService) -> None:
    del patients
    print("Attempting login with blank credentials...")
    try:
        auth.authenticate("", "")
    except AuthenticationError as error:
        print(f"Rejected as expected: {error}")
    print(f"Authenticated? {auth.session.is_authenticated}")


def show_role_actions_menu(auth: AuthService, patients: PatientService) -> None:
    del patients
    if auth.session.is_authenticated:
        show_role_actions(auth)
        return
    print("No authenticated session — no role actions available.")


def end_session(auth: AuthService, patients: PatientService) -> None:
    del patients
    if not auth.session.is_authenticated:
        print("Already unauthenticated.")
        return
    auth.logout()
    print("Session cleared.")


def show_doctor_dashboard(auth: AuthService) -> None:
    user = auth.enforce_role_access("view_dashboard")
    print("\n=== Doctor Dashboard ===")
    print(f"Welcome, Dr. session user '{user.username}' (user_id={user.user_id})")
    show_role_actions(auth)

    while True:
        print("\nDoctor menu:")
        print("  1) Show permitted actions")
        print("  2) Logout")
        print("  0) Back")
        choice = prompt_user("Select: ")
        if choice == "1":
            show_role_actions(auth)
        elif choice == "2":
            auth.logout()
            print("Session ended. You are logged out.")
            return
        elif choice == "0":
            return
        else:
            print("Invalid option.")


def print_main_menu(auth: AuthService) -> None:
    print("\n=== Module 1: Authentication & User Management ===")
    user = auth.session.current_user
    if user is None:
        print("Session: unauthenticated")
    else:
        print(f"Session: {user.username} ({user.role})")
    print("  1) Register patient access")
    print("  2) Authenticate doctor")
    print("  3) Try invalid login demo")
    print("  4) Show role-based actions")
    print("  5) End session / logout")
    print("  0) Exit Module 1")


def run_auth_menu(auth: AuthService, patients: PatientService) -> None:
    handlers = {
        "register_patient": register_patient,
        "authenticate_doctor": authenticate_doctor,
        "demo_invalid_login": demo_invalid_login,
        "show_role_actions": show_role_actions_menu,
        "end_session": end_session,
    }

    while True:
        print_main_menu(auth)
        choice = prompt_user("Select: ")
        if choice == "0":
            if auth.session.is_authenticated:
                auth.logout()
            print("Leaving Module 1.")
            return

        handler_name = MENU_HANDLERS.get(choice)
        if handler_name is None:
            print("Invalid option.")
            continue
        handlers[handler_name](auth, patients)
