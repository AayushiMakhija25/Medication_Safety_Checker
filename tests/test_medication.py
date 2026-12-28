import pytest

from src.exceptions import ValidationError
from src.models.medication import Medication
from src.services.auth_service import AuthService
from src.services.medication_service import MedicationService
from src.services.patient_service import PatientService

from tests.helpers import FakeRxNorm, identities


def _services(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    medications = MedicationService(
        auth,
        patients,
        rxnorm=FakeRxNorm(
            identities(
                lipitor=("atorvastatin", "83367"),
                atorvastatin=("atorvastatin", "83367"),
            )
        ),
    )
    patient, _user = patients.register_patient(
        full_name="Ada Patient",
        username="ada",
        password="secret1",
        date_of_birth="1990-01-01",
    )
    auth.authenticate_patient("ada", "secret1")
    return auth, patients, medications, patient


def _add(medications, patient_id, **overrides):
    payload = {
        "patient_id": patient_id,
        "product_name": "Lipitor",
        "dose_value": "10",
        "dose_unit": "mg",
        "frequency": "once daily",
        "route": "oral",
        "start_date": "2026-01-01",
        "prescriber": "Dr. Shah",
    }
    payload.update(overrides)
    return medications.add_medication(**payload)


def test_medication_stores_product_identity():
    medication = Medication(
        medication_id=1,
        product_name="amiodarone hydrochloride 200 MG Oral Tablet",
        generic_name="amiodarone",
        rxcui="834346",
        route="ORAL",
    )

    assert medication.product_name.startswith("amiodarone")
    assert medication.rxcui == "834346"


def test_uc11_records_medication_with_required_details(connection):
    _auth, _patients, medications, patient = _services(connection)

    record = _add(medications, patient.patient_id)

    assert record.patient_medication_id >= 1
    assert record.product_name == "Lipitor"
    assert record.dose_value == 10
    assert record.status == "Active"


def test_uc12_rejects_non_numeric_dose(connection):
    _auth, _patients, medications, patient = _services(connection)

    with pytest.raises(ValidationError):
        _add(medications, patient.patient_id, dose_value="ten")


def test_uc13_rejects_end_date_before_start_date(connection):
    _auth, _patients, medications, patient = _services(connection)

    with pytest.raises(ValidationError):
        _add(
            medications,
            patient.patient_id,
            start_date="2026-02-01",
            end_date="2026-01-01",
        )


def test_uc14_rejects_unsupported_unit_and_route(connection):
    _auth, _patients, medications, patient = _services(connection)

    with pytest.raises(ValidationError):
        _add(medications, patient.patient_id, dose_unit="spoons")
    with pytest.raises(ValidationError):
        _add(medications, patient.patient_id, route="unknown")


def test_uc15_update_preserves_record_id(connection):
    _auth, _patients, medications, patient = _services(connection)
    record = _add(medications, patient.patient_id)

    updated = medications.update_medication(
        record.patient_medication_id, dose_value="20"
    )

    assert updated.patient_medication_id == record.patient_medication_id
    assert updated.dose_value == 20


def test_uc16_doctor_discontinues_and_keeps_history(connection):
    auth, _patients, medications, patient = _services(connection)
    record = _add(medications, patient.patient_id)
    auth.logout()
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")

    discontinued = medications.discontinue_medication(
        record.patient_medication_id, "2026-03-01"
    )
    active = medications.list_active_medications(patient.patient_id)
    history = medications.list_medication_history(patient.patient_id)

    assert discontinued.status == "Discontinued"
    assert active == []
    assert history[0].patient_medication_id == record.patient_medication_id


def test_uc17_maps_brand_to_ingredient(connection):
    _auth, _patients, medications, patient = _services(connection)

    record = _add(medications, patient.patient_id, product_name="Lipitor")

    assert record.ingredient_name == "atorvastatin"
    assert record.rxcui == "83367"
