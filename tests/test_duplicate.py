import pytest

from src.models.safety_alert import CATEGORY_DUPLICATE
from src.services.duplicate_checker import DuplicateChecker

from tests.helpers import (
    PATIENT_PASSWORD,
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
        coumadin=("warfarin", "11289"),
        warfarin=("warfarin", "11289"),
        lipitor=("atorvastatin", "83367"),
        atorvastatin=("atorvastatin", "83367"),
        aspirin=("aspirin", "1191"),
    )


@pytest.fixture()
def duplicates(auth, patients):
    return DuplicateChecker(auth, patients)


@pytest.fixture()
def add(medications, patient):
    def add_record(product_name, dose_value="10"):
        return add_medication(
            medications, patient.patient_id, product_name, dose_value=dose_value
        )

    return add_record


def test_uc31_groups_brand_and_generic_records_by_ingredient(duplicates, patient, add):
    add("Coumadin")
    add("Warfarin", dose_value="5")
    add("Aspirin")

    groups = duplicates.group_active_medicines_by_ingredient(patient.patient_id)
    by_name = {group.ingredient_name: group for group in groups}

    assert set(by_name) == {"warfarin", "aspirin"}
    assert set(by_name["warfarin"].product_names) == {"Coumadin", "Warfarin"}
    assert by_name["aspirin"].product_names == ("Aspirin",)


def test_uc32_detects_duplicate_ingredients_across_products(
    connection, duplicates, patient, add
):
    add("Lipitor", dose_value="10")
    add("Atorvastatin", dose_value="20")
    add("Aspirin")

    result = duplicates.check_duplicates(patient.patient_id)
    stored = connection.execute(
        "SELECT category, message FROM safety_alerts WHERE analysis_id = ?",
        (result.analysis_id,),
    ).fetchone()

    assert len(result.findings) == 1
    group = result.findings[0].group
    assert group.ingredient_name == "atorvastatin"
    assert set(group.product_names) == {"Lipitor", "Atorvastatin"}
    assert [record.dose_value for record in group.records] == [10, 20]
    assert stored["category"] == CATEGORY_DUPLICATE
    assert "Lipitor" in stored["message"]
    assert "Atorvastatin" in stored["message"]


def test_group_uses_the_ingredient_rxcui(connection, duplicates, patient, add):
    add("Coumadin")
    with connection:
        connection.execute("UPDATE medications SET rxcui = NULL")

    groups = duplicates.group_active_medicines_by_ingredient(patient.patient_id)

    assert groups[0].identifier == "11289"


def test_uc32_does_not_treat_different_ingredients_as_duplicates(
    duplicates, patient, add
):
    add("Warfarin")
    add("Aspirin")

    result = duplicates.check_duplicates(patient.patient_id)

    assert result.findings == []
    assert len(result.groups) == 2


def test_uc33_ignores_discontinued_medicines(
    auth, medications, duplicates, patient, add
):
    add("Coumadin")
    discontinued = add("Warfarin")
    switch_to_doctor(auth)
    medications.discontinue_medication(discontinued.patient_medication_id, "2026-02-01")
    auth.logout()
    auth.authenticate_patient("ada", PATIENT_PASSWORD)

    result = duplicates.check_duplicates(patient.patient_id)

    assert result.findings == []
    assert len(result.groups) == 1
    assert result.groups[0].product_names == ("Coumadin",)


def test_unmapped_products_are_not_grouped_as_duplicates(duplicates, patient, add):
    add("UnknownBrand")
    add("AnotherUnknown")

    result = duplicates.check_duplicates(patient.patient_id)

    assert result.groups == []
    assert result.findings == []
    assert set(result.unmapped_products) == {"UnknownBrand", "AnotherUnknown"}


def test_patient_cannot_check_duplicates_for_another_profile(patients, duplicates, add):
    add("Aspirin")
    other = register_patient(patients, "other")

    with pytest.raises(PermissionError):
        duplicates.check_duplicates(other.patient_id)
