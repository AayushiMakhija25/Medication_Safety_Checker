import pytest

from src.database.dataset_repository import DatasetRepository
from src.database.ingredient_repository import IngredientRepository
from src.exceptions import ExternalSourceError, ValidationError
from src.models.medication import Medication
from src.services.medication_service import MedicationService

from tests.helpers import (
    add_medication,
    medication_service,
    register_patient,
    switch_to_doctor,
)


@pytest.fixture()
def medications(auth, patients):
    return medication_service(
        auth,
        patients,
        lipitor=("atorvastatin", "83367"),
        atorvastatin=("atorvastatin", "83367"),
    )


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


def test_uc11_records_medication_with_required_details(medications, patient):
    record = add_medication(medications, patient.patient_id)

    assert record.patient_medication_id >= 1
    assert record.product_name == "Lipitor"
    assert record.dose_value == 10
    assert record.status == "Active"


@pytest.mark.parametrize("dose", ["ten", "", "nan", "inf"])
def test_uc12_rejects_invalid_dose(medications, patient, dose):
    with pytest.raises(ValidationError):
        add_medication(medications, patient.patient_id, dose_value=dose)


def test_uc13_rejects_end_date_before_start_date(medications, patient):
    with pytest.raises(ValidationError):
        add_medication(
            medications,
            patient.patient_id,
            start_date="2026-02-01",
            end_date="2026-01-01",
        )


def test_uc14_rejects_unsupported_unit_and_route(medications, patient):
    with pytest.raises(ValidationError):
        add_medication(medications, patient.patient_id, dose_unit="spoons")
    with pytest.raises(ValidationError):
        add_medication(medications, patient.patient_id, route="unknown")


def test_uc15_update_preserves_record_id(medications, patient):
    record = add_medication(medications, patient.patient_id)

    updated = medications.update_medication(
        record.patient_medication_id, dose_value="20"
    )

    assert updated.patient_medication_id == record.patient_medication_id
    assert updated.dose_value == 20


def test_update_rejects_blank_values(medications, patient):
    record = add_medication(medications, patient.patient_id)

    with pytest.raises(ValidationError):
        medications.update_medication(record.patient_medication_id, frequency="")


def test_update_requires_login_before_lookup(medications):
    with pytest.raises(PermissionError):
        medications.update_medication(999, dose_value="5")


def test_uc16_doctor_discontinues_and_keeps_history(auth, medications, patient):
    record = add_medication(medications, patient.patient_id)
    switch_to_doctor(auth)

    discontinued = medications.discontinue_medication(
        record.patient_medication_id, "2026-03-01"
    )
    active = medications.list_active_medications(patient.patient_id)
    history = medications.list_medication_history(patient.patient_id)

    assert discontinued.status == "Discontinued"
    assert active == []
    assert history[0].patient_medication_id == record.patient_medication_id


def test_uc17_maps_brand_to_ingredient(medications, patient):
    record = add_medication(medications, patient.patient_id, product_name="Lipitor")

    assert record.ingredient_name == "atorvastatin"
    assert record.rxcui == "83367"


def test_unknown_product_stays_unmapped(medications, patient):
    record = add_medication(medications, patient.patient_id, product_name="Mystery")

    assert record.ingredient_id is None


def test_failed_lookup_leaves_product_unmapped(auth, patients, patient):
    class OfflineRxNorm:
        def resolve_ingredient(self, name):
            raise ExternalSourceError("offline")

    medications = MedicationService(auth, patients, rxnorm=OfflineRxNorm())

    record = add_medication(medications, patient.patient_id)

    assert record.ingredient_id is None


def test_stored_ingredient_without_rxcui_is_mapped(connection, medications, patient):
    ingredient_id = IngredientRepository(connection).ensure("sotalol", None)

    record = add_medication(medications, patient.patient_id, product_name="sotalol")

    assert record.ingredient_id == ingredient_id


def test_patient_cannot_change_another_patients_medication(
    auth, patients, medications, patient
):
    other = register_patient(patients, "other")
    switch_to_doctor(auth)
    record = add_medication(medications, other.patient_id)
    auth.logout()
    auth.authenticate_patient("ada", "secret1")

    with pytest.raises(PermissionError):
        medications.update_medication(record.patient_medication_id, dose_value="5")


def test_editing_one_medication_leaves_same_named_records_unchanged(
    medications, patient
):
    first = add_medication(medications, patient.patient_id)
    second = add_medication(medications, patient.patient_id)

    medications.update_medication(
        second.patient_medication_id, product_name="metformin", strength="500 mg"
    )

    unchanged = medications.list_active_medications(patient.patient_id)[0]
    assert unchanged.patient_medication_id == first.patient_medication_id
    assert unchanged.product_name == "Lipitor"
    assert unchanged.ingredient_name == "atorvastatin"
    assert unchanged.strength is None


def test_editing_a_previously_shared_medication_record(
    connection, medications, patient
):
    first = add_medication(medications, patient.patient_id)
    second = add_medication(medications, patient.patient_id)
    connection.execute(
        "UPDATE patient_medications SET medication_id = ? WHERE patient_medication_id = ?",
        (first.medication_id, second.patient_medication_id),
    )

    updated = medications.update_medication(
        second.patient_medication_id, product_name="metformin"
    )

    unchanged = medications.list_active_medications(patient.patient_id)[0]
    assert updated.product_name == "metformin"
    assert unchanged.product_name == "Lipitor"


def test_reference_import_does_not_change_patient_medications(
    connection, medications, patient
):
    record = add_medication(medications, patient.patient_id)
    other_ingredient = IngredientRepository(connection).ensure("metformin", "6809")

    DatasetRepository(connection).upsert_medication(
        product_name="Lipitor",
        generic_name="metformin",
        ingredient_id=other_ingredient,
        rxcui="6809",
    )

    unchanged = medications.list_active_medications(patient.patient_id)[0]
    assert unchanged.patient_medication_id == record.patient_medication_id
    assert unchanged.ingredient_name == "atorvastatin"
