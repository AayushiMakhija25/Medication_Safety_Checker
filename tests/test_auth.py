import sqlite3

import pytest

from src.cli.app_menu import login_patient
from src.exceptions import AuthenticationError
from src.main import build_app_services
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService


@pytest.fixture()
def auth(connection):
    service = AuthService(connection)
    service.ensure_default_doctor("doc1", "docpass1")
    return service


def _register(patients, username="ada"):
    return patients.register_patient(
        full_name="Ada Patient",
        username=username,
        password="secret1",
        date_of_birth="1990-01-01",
    )


def test_register_patient_returns_unique_patient_id(auth):
    patient, user = _register(PatientService(auth))

    assert patient.patient_id >= 1
    assert user.role == "patient"
    assert user.patient_id == patient.patient_id


def test_failed_registration_leaves_no_user(auth, monkeypatch):
    patients = PatientService(auth)

    def fail_insert(**_fields):
        raise sqlite3.IntegrityError("insert failed")

    monkeypatch.setattr(patients.patients, "insert", fail_insert)

    with pytest.raises(sqlite3.IntegrityError):
        _register(patients)

    assert auth.users.find_by_username("ada") is None


def test_authenticate_doctor_with_valid_credentials(auth):
    user = auth.authenticate_doctor("doc1", "docpass1")

    assert user.role == "doctor"
    assert auth.session.is_authenticated
    auth.enforce_role_access("view_dashboard")


def test_wrong_role_login_is_not_recorded_as_success(auth, connection):
    with pytest.raises(AuthenticationError):
        auth.authenticate_patient("doc1", "docpass1")

    actions = [
        row["action"] for row in connection.execute("SELECT action FROM audit_logs")
    ]
    assert "login_success" not in actions
    assert "patient_login_rejected_wrong_role" in actions
    assert not auth.session.is_authenticated


def test_patient_without_profile_is_logged_out(connection, monkeypatch):
    app = build_app_services(connection)
    app.auth.insert_user_without_commit("orphan", "secret1", "patient")
    monkeypatch.setattr("builtins.input", lambda _label: "orphan")
    monkeypatch.setattr("src.cli.app_menu.getpass", lambda _label: "secret1")

    login_patient(app)

    assert not app.auth.session.is_authenticated


def test_blank_login_keeps_session_unauthenticated(auth):
    with pytest.raises(AuthenticationError):
        auth.authenticate("", "")

    assert not auth.session.is_authenticated


def test_wrong_password_keeps_session_unauthenticated(auth):
    with pytest.raises(AuthenticationError):
        auth.authenticate("doc1", "wrong-password")

    assert not auth.session.is_authenticated


def test_patient_cannot_open_doctor_dashboard(auth):
    _register(PatientService(auth), "pat1")
    auth.authenticate("pat1", "secret1")

    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_dashboard")


def test_doctor_cannot_use_patient_only_action(auth):
    auth.authenticate_doctor("doc1", "docpass1")

    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_own_profile")


def test_logout_clears_doctor_session(auth):
    auth.authenticate_doctor("doc1", "docpass1")

    auth.logout()

    assert not auth.session.is_authenticated
    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_dashboard")
