import pytest

from src.services.auth_service import AuthService
from src.services.duplicate_checker import DuplicateChecker
from src.services.medication_service import MedicationService
from src.services.patient_service import PatientService

from tests.helpers import FakeRxNorm, identities


def _setup(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    medications = MedicationService(
        auth,
        patients,
        rxnorm=FakeRxNorm(
            identities(
                coumadin=("warfarin", "11289"),
                warfarin=("warfarin", "11289"),
                lipitor=("atorvastatin", "83367"),
                atorvastatin=("atorvastatin", "83367"),
                aspirin=("aspirin", "1191"),
            )
        ),
    )
    duplicates = DuplicateChecker(auth, patients)
    patient, _user = patients.register_patient(
        full_name="Ada Patient",
        username="ada",
        password="secret1",
        date_of_birth="1990-01-01",
    )
    auth.authenticate_patient("ada", "secret1")
    return auth, patients, medications, duplicates, patient


def _add(medications, patient_id, product_name, dose_value="10"):
    return medications.add_medication(
        patient_id=patient_id,
        product_name=product_name,
        dose_value=dose_value,
        dose_unit="mg",
        frequency="once daily",
        route="oral",
        start_date="2026-01-01",
        prescriber="Dr. Shah",
    )


def test_uc31_groups_brand_and_generic_records_by_ingredient(connection):
    _auth, _patients, medications, duplicates, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "Warfarin", dose_value="5")
    _add(medications, patient.patient_id, "Aspirin")

    groups = duplicates.group_active_medicines_by_ingredient(patient.patient_id)
    by_name = {group.ingredient_name: group for group in groups}

    assert set(by_name) == {"warfarin", "aspirin"}
    assert set(by_name["warfarin"].product_names) == {"Coumadin", "Warfarin"}
    assert by_name["aspirin"].product_names == ("Aspirin",)


def test_uc32_detects_duplicate_ingredients_across_products(connection):
    _auth, _patients, medications, duplicates, patient = _setup(connection)
    _add(medications, patient.patient_id, "Lipitor", dose_value="10")
    _add(medications, patient.patient_id, "Atorvastatin", dose_value="20")
    _add(medications, patient.patient_id, "Aspirin")

    result = duplicates.check_duplicates(patient.patient_id)
    stored = connection.execute(
        """
        SELECT category, rule_id, message
        FROM safety_alerts
        WHERE analysis_id = ?
        """,
        (result.analysis_id,),
    ).fetchone()

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.ingredient_name == "atorvastatin"
    assert set(finding.product_names) == {"Lipitor", "Atorvastatin"}
    assert finding.records[0].dose_value == 10
    assert finding.records[1].dose_value == 20
    assert stored["category"] == "duplicate_ingredient"
    assert "Lipitor" in stored["message"]
    assert "Atorvastatin" in stored["message"]


def test_uc32_does_not_treat_same_class_as_duplicate(connection):
    _auth, _patients, medications, duplicates, patient = _setup(connection)
    _add(medications, patient.patient_id, "Warfarin")
    _add(medications, patient.patient_id, "Aspirin")

    result = duplicates.check_duplicates(patient.patient_id)

    assert result.findings == []
    assert len(result.groups) == 2


def test_uc33_ignores_discontinued_medicines(connection):
    auth, _patients, medications, duplicates, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    discontinued = _add(medications, patient.patient_id, "Warfarin")
    auth.logout()
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")
    medications.discontinue_medication(discontinued.patient_medication_id, "2026-02-01")
    auth.logout()
    auth.authenticate_patient("ada", "secret1")

    result = duplicates.check_duplicates(patient.patient_id)
    groups = duplicates.group_active_medicines_by_ingredient(patient.patient_id)

    assert result.findings == []
    assert len(groups) == 1
    assert groups[0].product_names == ("Coumadin",)


def test_unmapped_products_are_not_grouped_as_duplicates(connection):
    _auth, _patients, medications, duplicates, patient = _setup(connection)
    _add(medications, patient.patient_id, "UnknownBrand")
    _add(medications, patient.patient_id, "AnotherUnknown")

    result = duplicates.check_duplicates(patient.patient_id)

    assert result.groups == []
    assert result.findings == []
    assert set(result.unmapped_products) == {"UnknownBrand", "AnotherUnknown"}


def test_patient_cannot_check_duplicates_for_another_profile(connection):
    _auth, patients, medications, duplicates, patient = _setup(connection)
    _add(medications, patient.patient_id, "Aspirin")
    other, _user = patients.register_patient(
        full_name="Other Patient",
        username="other",
        password="secret1",
        date_of_birth="1992-02-02",
    )

    with pytest.raises(PermissionError):
        duplicates.check_duplicates(other.patient_id)
