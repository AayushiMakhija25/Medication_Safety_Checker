import pytest

from src.exceptions import ValidationError
from src.models.dosage import STATUS_NOT_EVALUATED, STATUS_OUT_OF_RANGE, STATUS_PASS
from src.services.auth_service import AuthService
from src.services.dosage_validator import DosageValidator
from src.services.medication_service import MedicationService
from src.services.patient_service import PatientService
from src.utils.dose_units import convert_dose, units_are_compatible

from tests.helpers import FakeRxNorm, identities


def _fake_rxnorm() -> FakeRxNorm:
    return FakeRxNorm(
        identities(
            lipitor=("atorvastatin", "83367"),
            atorvastatin=("atorvastatin", "83367"),
            aspirin=("aspirin", "1191"),
        )
    )


def _setup(connection, *, age_dob="1990-01-01", sex="female"):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    medications = MedicationService(auth, patients, rxnorm=_fake_rxnorm())
    validator = DosageValidator(auth, patients)
    patient, _user = patients.register_patient(
        full_name="Ada Patient",
        username="ada",
        password="secret1",
        date_of_birth=age_dob,
        sex=sex,
    )
    auth.authenticate_patient("ada", "secret1")
    return auth, patients, medications, validator, patient


def _add(medications, patient_id, **overrides):
    payload = {
        "patient_id": patient_id,
        "product_name": "Lipitor",
        "dose_value": "20",
        "dose_unit": "mg",
        "frequency": "once daily",
        "route": "oral",
        "start_date": "2026-01-01",
        "prescriber": "Dr. Shah",
        "dosage_form": "tablet",
    }
    payload.update(overrides)
    return medications.add_medication(**payload)


def _ingredient_id(connection, name="atorvastatin") -> int:
    row = connection.execute(
        "SELECT ingredient_id FROM ingredients WHERE lower(name) = lower(?)",
        (name,),
    ).fetchone()
    return row["ingredient_id"]


def _insert_rule(connection, **overrides):
    payload = {
        "ingredient_id": _ingredient_id(connection),
        "formulation": "tablet",
        "route": "oral",
        "population_scope": "adult",
        "min_value": 10.0,
        "max_value": 80.0,
        "unit": "mg",
        "source_url": "https://example.test/atorvastatin-dose",
        "reviewed_by": "prototype demonstration rule",
        "review_date": "2026-01-01",
        "active": 1,
    }
    payload.update(overrides)
    connection.execute(
        """
        INSERT INTO dosage_rules (
            ingredient_id, formulation, route, population_scope,
            min_value, max_value, unit, source_url, reviewed_by, review_date, active
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload["ingredient_id"],
            payload["formulation"],
            payload["route"],
            payload["population_scope"],
            payload["min_value"],
            payload["max_value"],
            payload["unit"],
            payload["source_url"],
            payload["reviewed_by"],
            payload["review_date"],
            payload["active"],
        ),
    )
    connection.commit()


def test_uc34_finds_rule_only_when_qualifiers_match(connection):
    _auth, patients, medications, validator, patient = _setup(connection)
    record = _add(medications, patient.patient_id)
    _insert_rule(connection)
    _insert_rule(connection, route="intravenous", source_url="https://example.test/iv")

    matched = validator.find_applicable_rule(record, patients.find_patient(patient.patient_id))

    assert matched is not None
    assert matched.route == "oral"
    assert matched.formulation == "tablet"


def test_uc35_checks_unit_compatibility(connection):
    assert units_are_compatible("mg", "mg")
    assert units_are_compatible("mcg", "mg")
    assert not units_are_compatible("mg", "ml")
    assert not units_are_compatible("tablet", "mg")


def test_uc36_converts_only_supported_units():
    assert convert_dose(10000, "mcg", "mg") == 10
    assert convert_dose(1, "g", "mg") == 1000
    with pytest.raises(ValidationError):
        convert_dose(1, "mg", "ml")


def test_uc37_accepts_dose_within_configured_range(connection):
    _auth, _patients, medications, validator, patient = _setup(connection)
    _add(medications, patient.patient_id, dose_value="20", dose_unit="mg")
    _insert_rule(connection)

    result = validator.check_dosages(patient.patient_id)

    assert result.items[0].status == STATUS_PASS
    assert result.findings == []


def test_uc36_and_uc37_convert_then_accept_compatible_dose(connection):
    _auth, _patients, medications, validator, patient = _setup(connection)
    _add(medications, patient.patient_id, dose_value="20000", dose_unit="mcg")
    _insert_rule(connection)

    result = validator.check_dosages(patient.patient_id)

    assert result.items[0].status == STATUS_PASS
    assert result.items[0].converted_dose == 20


def test_uc38_flags_dose_outside_configured_range(connection):
    _auth, _patients, medications, validator, patient = _setup(connection)
    _add(medications, patient.patient_id, dose_value="120", dose_unit="mg")
    _insert_rule(connection)

    result = validator.check_dosages(patient.patient_id)
    stored = connection.execute(
        "SELECT category, source_url FROM safety_alerts WHERE analysis_id = ?",
        (result.analysis_id,),
    ).fetchone()

    assert result.items[0].status == STATUS_OUT_OF_RANGE
    assert len(result.findings) == 1
    assert stored["category"] == "dosage"
    assert stored["source_url"] == "https://example.test/atorvastatin-dose"
    assert result.items[0].review_date == "2026-01-01"


def test_uc39_marks_missing_rule_or_factors_as_not_evaluated(connection):
    _auth, _patients, medications, validator, patient = _setup(connection)
    _add(medications, patient.patient_id, product_name="Aspirin", dose_value="81")

    no_rule = validator.check_dosages(patient.patient_id)
    assert no_rule.items[0].status == STATUS_NOT_EVALUATED

    _add(medications, patient.patient_id, dosage_form=None)
    _insert_rule(connection, formulation="tablet")
    missing_form = validator.check_dosages(patient.patient_id)
    lipitor = next(item for item in missing_form.items if item.product_name == "Lipitor")
    assert lipitor.status == STATUS_NOT_EVALUATED


def test_uc39_incompatible_units_are_not_evaluated(connection):
    _auth, _patients, medications, validator, patient = _setup(connection)
    _add(medications, patient.patient_id, dose_unit="tablet", dose_value="1")
    _insert_rule(connection)

    result = validator.check_dosages(patient.patient_id)

    assert result.items[0].status == STATUS_NOT_EVALUATED
    assert result.findings == []


def test_uc39_missing_age_for_adult_rule_is_not_evaluated(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    medications = MedicationService(auth, patients, rxnorm=_fake_rxnorm())
    validator = DosageValidator(auth, patients)
    patient, _user = patients.register_patient(
        full_name="No Age",
        username="noage",
        password="secret1",
        age="40",
        sex="female",
    )
    connection.execute(
        "UPDATE patients SET age = NULL, date_of_birth = NULL WHERE patient_id = ?",
        (patient.patient_id,),
    )
    connection.commit()
    auth.authenticate_patient("noage", "secret1")
    _add(medications, patient.patient_id)
    _insert_rule(connection)

    result = validator.check_dosages(patient.patient_id)

    assert result.items[0].status == STATUS_NOT_EVALUATED
