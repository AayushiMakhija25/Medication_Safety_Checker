import sqlite3
from pathlib import Path

import pytest

from src.database.db_connection import SCHEMA_PATH
from src.services.auth_service import AuthenticationError, AuthService
from src.services.patient_service import PatientService


@pytest.fixture()
def connection(tmp_path: Path):
    db_path = tmp_path / "test_auth.db"
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    connection.executescript(schema)
    yield connection
    connection.close()


def test_uc01_register_patient_returns_unique_patient_id(connection):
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
    loaded = patients.get_patient(patient.patient_id)
    assert loaded is not None
    assert loaded.full_name == "Ada Patient"


def test_uc02_authenticate_doctor_with_valid_credentials(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")
    user = auth.authenticate_doctor("doc1", "docpass1")
    assert user.role == "doctor"
    assert auth.session.is_authenticated
    auth.enforce_role_access("view_dashboard")


def test_uc03_reject_invalid_login_keeps_session_unauthenticated(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")

    with pytest.raises(AuthenticationError):
        auth.authenticate("", "")
    assert not auth.session.is_authenticated

    with pytest.raises(AuthenticationError):
        auth.authenticate("doc1", "wrong-password")
    assert not auth.session.is_authenticated


def test_uc04_role_based_access_for_patient_and_doctor(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    patients.register_patient(
        full_name="Pat",
        username="pat1",
        password="secret1",
    )
    auth.authenticate("pat1", "secret1")
    assert "view_own_profile" in auth.permitted_actions()
    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_dashboard")

    auth.logout()
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")
    assert "view_dashboard" in auth.permitted_actions()
    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_own_profile")


def test_uc05_end_doctor_session_clears_auth(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")
    assert auth.session.is_authenticated
    auth.logout()
    assert not auth.session.is_authenticated
    with pytest.raises(PermissionError):
        auth.enforce_role_access("view_dashboard")
