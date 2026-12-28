import sqlite3
from pathlib import Path

import pytest

from src.database.db_connection import get_connection, initialize_database
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService

from tests.helpers import PATIENT_PASSWORD, register_patient


@pytest.fixture()
def connection(tmp_path: Path) -> sqlite3.Connection:
    db_path = tmp_path / "test_medication_safety.db"
    initialize_database(db_path)
    connection = get_connection(db_path)
    yield connection
    connection.close()


@pytest.fixture()
def auth(connection):
    return AuthService(connection)


@pytest.fixture()
def patients(auth):
    return PatientService(auth)


@pytest.fixture()
def patient(auth, patients):
    registered = register_patient(patients, "ada")
    auth.authenticate_patient("ada", PATIENT_PASSWORD)
    return registered
