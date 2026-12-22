from src.services.patient_service import PatientService


def test_get_patient_returns_registered_profile(connection):
    patients = PatientService(connection=connection)
    patient, _user = patients.register_patient(
        full_name="Ada Patient",
        username="ada",
        password="secret1",
    )

    loaded = patients.get_patient(patient.patient_id)

    assert loaded is not None
    assert loaded.full_name == "Ada Patient"


def test_get_patient_returns_none_for_unknown_id(connection):
    patients = PatientService(connection=connection)

    assert patients.get_patient(999) is None
