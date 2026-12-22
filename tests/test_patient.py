import pytest

from src.exceptions import DuplicatePatientError, PatientNotFoundError, ValidationError
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService


def _register(patients: PatientService, username: str = "ada", **overrides):
    payload = {
        "full_name": "Ada Patient",
        "username": username,
        "password": "secret1",
        "date_of_birth": "1990-01-01",
        "sex": "female",
    }
    payload.update(overrides)
    return patients.register_patient(**payload)


def test_get_patient_returns_registered_profile(connection):
    patients = PatientService(connection=connection)
    patient, _user = _register(patients)

    loaded = patients.get_patient(patient.patient_id)

    assert loaded is not None
    assert loaded.full_name == "Ada Patient"
    assert loaded.age is not None


def test_uc06_rejects_duplicate_patient_id(connection):
    patients = PatientService(connection=connection)
    patient, _user = _register(patients)

    with pytest.raises(DuplicatePatientError):
        _register(patients, username="ada2", patient_id=patient.patient_id)


def test_uc07_rejects_missing_birth_details(connection):
    patients = PatientService(connection=connection)

    with pytest.raises(ValidationError):
        patients.register_patient(
            full_name="Ada Patient",
            username="ada",
            password="secret1",
        )


def test_uc07_rejects_invalid_date_of_birth(connection):
    patients = PatientService(connection=connection)

    with pytest.raises(ValidationError):
        _register(patients, date_of_birth="01-01-1990")


def test_uc08_doctor_finds_patient_by_id(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    patient, _user = _register(patients)
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")

    found = patients.search_patient(patient.patient_id)

    assert found.full_name == "Ada Patient"


def test_uc08_returns_not_found_for_unknown_id(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")

    with pytest.raises(PatientNotFoundError):
        patients.search_patient(999)


def test_uc09_update_keeps_same_patient_id(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    patient, _user = _register(patients)
    auth.authenticate_patient("ada", "secret1")

    updated = patients.update_patient(patient.patient_id, full_name="Ada Lovelace")

    assert updated.patient_id == patient.patient_id
    assert updated.full_name == "Ada Lovelace"


def test_uc10_selects_patient_profile_for_screening(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    patient, _user = _register(patients)
    auth.authenticate_patient("ada", "secret1")

    selected = patients.select_patient_for_screening(patient.patient_id)

    assert selected.patient_id == patient.patient_id
    assert auth.session.selected_patient_id == patient.patient_id
