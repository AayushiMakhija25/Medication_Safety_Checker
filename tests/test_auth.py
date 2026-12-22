import pytest

from src.exceptions import AuthenticationError
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService


def test_register_patient_returns_unique_patient_id(connection):
    patients = PatientService(connection=connection)

    patient, user = patients.register_patient(
        full_name="Ada Patient",
        username="ada",
        password="secret1",
        date_of_birth="1990-01-01",
    )

    assert patient.patient_id >= 1
    assert user.role == "patient"
    assert user.patient_id == patient.patient_id


def test_authenticate_doctor_with_valid_credentials(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")

    user = auth.authenticate_doctor("doc1", "docpass1")

    assert user.role == "doctor"
    assert auth.session.is_authenticated
    auth.enforce_role_access("view_dashboard")


def test_blank_login_keeps_session_unauthenticated(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")

    with pytest.raises(AuthenticationError):
        auth.authenticate("", "")

    assert not auth.session.is_authenticated


def test_wrong_password_keeps_session_unauthenticated(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")

    with pytest.raises(AuthenticationError):
        auth.authenticate("doc1", "wrong-password")

    assert not auth.session.is_authenticated


def test_patient_cannot_open_doctor_dashboard(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    patients.register_patient(
        full_name="Pat",
        username="pat1",
        password="secret1",
        date_of_birth="1991-02-02",
    )
    auth.authenticate("pat1", "secret1")

    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_dashboard")


def test_doctor_cannot_use_patient_only_action(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")

    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_own_profile")


def test_logout_clears_doctor_session(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")

    auth.logout()

    assert not auth.session.is_authenticated
    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_dashboard")
