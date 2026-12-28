import pytest

from src.exceptions import DuplicatePatientError, PatientNotFoundError, ValidationError
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.utils.validators import age_from_date_of_birth


@pytest.fixture()
def auth(connection):
    service = AuthService(connection)
    service.ensure_default_doctor("doc1", "docpass1")
    return service


@pytest.fixture()
def patient(patients):
    registered, _user = _register(patients)
    return registered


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


def _as_doctor(auth):
    auth.authenticate_doctor("doc1", "docpass1")


def _as_patient(auth):
    auth.authenticate_patient("ada", "secret1")


def test_find_patient_returns_registered_profile(patients, patient):
    loaded = patients.find_patient(patient.patient_id)

    assert loaded is not None
    assert loaded.full_name == "Ada Patient"
    assert loaded.age is not None


def test_uc06_rejects_duplicate_patient_id(patients, patient):
    with pytest.raises(DuplicatePatientError):
        _register(patients, username="ada2", patient_id=patient.patient_id)


def test_uc07_rejects_missing_birth_details(patients):
    with pytest.raises(ValidationError):
        _register(patients, date_of_birth=None)


def test_uc07_rejects_invalid_date_of_birth(patients):
    with pytest.raises(ValidationError):
        _register(patients, date_of_birth="01-01-1990")


def test_uc07_rejects_invalid_age(patients):
    with pytest.raises(ValidationError):
        _register(patients, age=200)


def test_uc07_rejects_invalid_sex(patients):
    with pytest.raises(ValidationError):
        _register(patients, sex="unknown")


def test_uc08_doctor_finds_patient_by_id(auth, patients, patient):
    _as_doctor(auth)

    found = patients.search_patient(patient.patient_id)

    assert found.full_name == "Ada Patient"


def test_uc08_returns_not_found_for_unknown_id(auth, patients):
    _as_doctor(auth)

    with pytest.raises(PatientNotFoundError):
        patients.search_patient(999)


def test_uc09_update_keeps_same_patient_id(auth, patients, patient):
    _as_patient(auth)

    updated = patients.update_patient(patient.patient_id, full_name="Ada Lovelace")

    assert updated.patient_id == patient.patient_id
    assert updated.full_name == "Ada Lovelace"


def test_updating_date_of_birth_recalculates_age(auth, patients, patient):
    _as_patient(auth)

    updated = patients.update_patient(patient.patient_id, date_of_birth="2010-01-01")

    assert updated.age == age_from_date_of_birth("2010-01-01")


def test_optional_profile_fields_round_trip(auth, patients):
    registered, _user = _register(patients, optional_profile_fields={"city": "Pune"})
    _as_patient(auth)

    loaded = patients.require_patient(registered.patient_id)
    updated = patients.update_patient(
        registered.patient_id, optional_profile_fields={"city": "Delhi"}
    )

    assert loaded.optional_profile_fields == {"city": "Pune"}
    assert updated.optional_profile_fields == {"city": "Delhi"}


def test_uc10_selects_patient_profile_for_screening(auth, patients, patient):
    _as_patient(auth)

    selected = patients.select_patient_for_screening(patient.patient_id)

    assert selected.patient_id == patient.patient_id
    assert auth.session.selected_patient_id == patient.patient_id


def test_patient_cannot_update_another_profile(auth, patients, patient):
    other, _user = _register(patients, username="other")
    _as_patient(auth)

    with pytest.raises(PermissionError):
        patients.update_patient(other.patient_id, full_name="Changed")


def test_patient_cannot_select_another_profile(auth, patients, patient):
    other, _user = _register(patients, username="other")
    _as_patient(auth)

    with pytest.raises(PermissionError):
        patients.select_patient_for_screening(other.patient_id)


def test_profile_actions_require_login_before_lookup(patients):
    with pytest.raises(PermissionError):
        patients.update_patient(999, full_name="Changed")
    with pytest.raises(PermissionError):
        patients.select_patient_for_screening(999)
