import pytest

from src.data.demo_dosage_rules import DEMO_DOSAGE_RULES
from src.data.dosage_seed import seed_demo_dosage_rules
from src.exceptions import ValidationError
from src.models.dosage import (
    NO_RULE_MESSAGE,
    NOT_EVALUATED_MESSAGE,
    STATUS_NOT_EVALUATED,
    STATUS_OUT_OF_RANGE,
    STATUS_PASS,
)
from src.models.safety_alert import CATEGORY_DOSAGE
from src.services.dosage_validator import DosageValidator
from src.utils.dose_units import convert_dose, units_are_compatible

from tests.helpers import add_medication, insert_dosage_rule, medication_service


@pytest.fixture()
def medications(auth, patients):
    return medication_service(
        auth,
        patients,
        lipitor=("atorvastatin", "83367"),
        atorvastatin=("atorvastatin", "83367"),
        aspirin=("aspirin", "1191"),
    )


@pytest.fixture()
def validator(auth, patients):
    return DosageValidator(auth, patients)


@pytest.fixture()
def add(medications, patient):
    def add_record(**overrides):
        fields = {"dose_value": "20", "dosage_form": "tablet", **overrides}
        return add_medication(medications, patient.patient_id, **fields)

    return add_record


@pytest.fixture()
def check(validator, patient):
    return lambda: validator.check_dosages(patient.patient_id)


def test_uc34_finds_rule_only_when_qualifiers_match(
    connection, validator, patient, add
):
    record = add()
    insert_dosage_rule(connection)
    insert_dosage_rule(
        connection, route="intravenous", source_url="https://example.test/iv"
    )

    matched = validator.find_applicable_rule(record, patient)

    assert matched is not None
    assert matched.route == "oral"
    assert matched.formulation == "tablet"


def test_rule_with_a_range_is_preferred_over_a_label_import(
    connection, validator, patient, add
):
    record = add()
    insert_dosage_rule(
        connection,
        population_scope="Take once daily.",
        min_value=None,
        max_value=None,
        unit=None,
        source_url="https://example.test/label",
    )
    insert_dosage_rule(connection, formulation=None)

    matched = validator.find_applicable_rule(record, patient)

    assert matched.has_range


def test_uc35_checks_unit_compatibility():
    assert units_are_compatible("mg", "mg")
    assert units_are_compatible("mcg", "mg")
    assert not units_are_compatible("mg", "ml")
    assert not units_are_compatible("tablet", "mg")


def test_uc36_converts_only_supported_units():
    assert convert_dose(10000, "mcg", "mg") == 10
    assert convert_dose(1, "g", "mg") == 1000
    with pytest.raises(ValidationError):
        convert_dose(1, "mg", "ml")


def test_uc37_accepts_dose_within_configured_range(connection, add, check):
    add(dose_value="20", dose_unit="mg")
    insert_dosage_rule(connection)

    result = check()

    assert result.items[0].status == STATUS_PASS
    assert result.findings == []


def test_uc36_and_uc37_convert_then_accept_compatible_dose(connection, add, check):
    add(dose_value="20000", dose_unit="mcg")
    insert_dosage_rule(connection)

    result = check()

    assert result.items[0].status == STATUS_PASS
    assert result.items[0].converted_dose == 20


def test_uc38_flags_dose_outside_configured_range(connection, add, check):
    add(dose_value="120", dose_unit="mg")
    insert_dosage_rule(connection)

    result = check()
    stored = result.stored_alerts[0]

    assert result.items[0].status == STATUS_OUT_OF_RANGE
    assert len(result.findings) == 1
    assert stored.category == CATEGORY_DOSAGE
    assert stored.source_url == "https://example.test/atorvastatin-dose"
    assert result.items[0].rule.review_date == "2026-01-01"


def test_uc39_missing_rule_is_not_evaluated(add, check):
    add(product_name="Aspirin", dose_value="81")

    item = check().items[0]

    assert item.status == STATUS_NOT_EVALUATED
    assert item.message == NO_RULE_MESSAGE


def test_uc39_missing_dosage_form_is_not_evaluated(connection, add, check):
    add(dosage_form=None)
    insert_dosage_rule(connection, formulation="tablet")

    item = check().items[0]

    assert item.status == STATUS_NOT_EVALUATED
    assert item.message == NOT_EVALUATED_MESSAGE


def test_mismatched_route_outranks_a_missing_dosage_form(connection, add, check):
    add(dosage_form=None)
    insert_dosage_rule(connection, route="intravenous")

    assert check().items[0].message == NO_RULE_MESSAGE


def test_uc39_incompatible_units_are_not_evaluated(connection, add, check):
    add(dose_unit="tablet", dose_value="1")
    insert_dosage_rule(connection)

    result = check()

    assert result.items[0].status == STATUS_NOT_EVALUATED
    assert result.findings == []


def test_uc39_missing_age_for_adult_rule_is_not_evaluated(
    connection, patient, add, check
):
    with connection:
        connection.execute(
            "UPDATE patients SET age = NULL, date_of_birth = NULL WHERE patient_id = ?",
            (patient.patient_id,),
        )
    add()
    insert_dosage_rule(connection)

    assert check().items[0].status == STATUS_NOT_EVALUATED


def test_demo_dosage_rules_are_seeded_once(connection):
    assert seed_demo_dosage_rules(connection) == len(DEMO_DOSAGE_RULES)
    assert seed_demo_dosage_rules(connection) == 0
