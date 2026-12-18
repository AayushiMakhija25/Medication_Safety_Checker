"""Interactive CLI for Module 1 — Authentication & User Management."""

from __future__ import annotations

from getpass import getpass

from src.services.auth_service import AuthenticationError, AuthService
from src.services.patient_service import PatientService


def _prompt(label: str) -> str:
    return input(label).strip()


def _show_role_actions(auth: AuthService) -> None:
    actions = auth.permitted_actions()
    role = auth.session.current_user.role if auth.session.current_user else "none"
    print(f"\nRole-based actions for '{role}':")
    if not actions:
        print("  (none — unauthenticated)")
        return
    for action in actions:
        print(f"  - {action}")


def _doctor_dashboard(auth: AuthService) -> None:
    user = auth.enforce_role_access("view_dashboard")
    print("\n=== Doctor Dashboard ===")
    print(f"Welcome, Dr. session user '{user.username}' (user_id={user.user_id})")
    _show_role_actions(auth)

    while True:
        print("\nDoctor menu:")
        print("  1) Show permitted actions (UC04)")
        print("  2) Logout (UC05)")
        print("  0) Back")
        choice = _prompt("Select: ")
        if choice == "1":
            _show_role_actions(auth)
        elif choice == "2":
            auth.logout()
            print("Session ended. You are logged out.")
            return
        elif choice == "0":
            return
        else:
            print("Invalid option.")


def run_auth_menu(auth: AuthService, patients: PatientService) -> None:
    while True:
        authenticated = auth.session.is_authenticated
        user = auth.session.current_user
        print("\n=== Module 1: Authentication & User Management ===")
        if authenticated and user:
            print(f"Session: {user.username} ({user.role})")
        else:
            print("Session: unauthenticated")

        print("  1) Register patient access (UC01)")
        print("  2) Authenticate doctor (UC02)")
        print("  3) Try invalid login demo (UC03)")
        print("  4) Show role-based actions (UC04)")
        print("  5) End session / logout (UC05)")
        print("  0) Exit Module 1")
        choice = _prompt("Select: ")

        if choice == "1":
            try:
                full_name = _prompt("Full name: ")
                date_of_birth = _prompt("Date of birth (YYYY-MM-DD, optional): ") or None
                username = _prompt("Username: ")
                password = getpass("Password: ")
                patient, user = patients.register_patient(
                    full_name=full_name,
                    username=username,
                    password=password,
                    date_of_birth=date_of_birth,
                )
                print(
                    f"Patient registered. Unique Patient ID: {patient.patient_id} "
                    f"(username={user.username})"
                )
            except (ValueError, AuthenticationError) as exc:
                print(f"Registration failed: {exc}")

        elif choice == "2":
            username = _prompt("Doctor username: ")
            password = getpass("Doctor password: ")
            try:
                user = auth.authenticate_doctor(username, password)
                print(f"Doctor authenticated: {user.username}")
                _doctor_dashboard(auth)
            except AuthenticationError as exc:
                print(f"Access denied: {exc}")
                print("Session remains unauthenticated.")

        elif choice == "3":
            print("Attempting login with blank credentials...")
            try:
                auth.authenticate("", "")
            except AuthenticationError as exc:
                print(f"Rejected as expected: {exc}")
            print(f"Authenticated? {auth.session.is_authenticated}")

        elif choice == "4":
            if not auth.session.is_authenticated:
                print("No authenticated session — no role actions available.")
            else:
                _show_role_actions(auth)

        elif choice == "5":
            if not auth.session.is_authenticated:
                print("Already unauthenticated.")
            else:
                auth.logout()
                print("Session cleared.")

        elif choice == "0":
            if auth.session.is_authenticated:
                auth.logout()
            print("Leaving Module 1.")
            return

        else:
            print("Invalid option.")
