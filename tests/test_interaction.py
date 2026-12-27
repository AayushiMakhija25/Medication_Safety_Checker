import pytest

from src.models.interaction import NO_MATCH_MESSAGE, SEVERITY_NOT_SUPPLIED
from src.services.auth_service import AuthService
from src.services.interaction_checker import InteractionChecker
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
                aspirin=("aspirin", "1191"),
                glucophage=("metformin", "6809"),
                metformin=("metformin", "6809"),
            )
        ),
    )
    checker = InteractionChecker(auth, patients)
    patient, _user = patients.register_patient(
        full_name="Ada Patient",
        username="ada",
        password="secret1",
        date_of_birth="1990-01-01",
    )
    auth.authenticate_patient("ada", "secret1")
    return auth, patients, medications, checker, patient


def _add(medications, patient_id, product_name):
    return medications.add_medication(
        patient_id=patient_id,
        product_name=product_name,
        dose_value="10",
        dose_unit="mg",
        frequency="once daily",
        route="oral",
        start_date="2026-01-01",
        prescriber="Dr. Shah",
    )


def _ingredient_id(connection, name: str) -> int:
    row = connection.execute(
        "SELECT ingredient_id FROM ingredients WHERE lower(name) = lower(?)",
        (name,),
    ).fetchone()
    return row["ingredient_id"]


def _insert_rule(
    connection,
    *,
    ingredient_a: str,
    ingredient_b: str,
    active: int = 1,
    source_record_id: str = "pair-1",
    severity: str | None = None,
    description: str = "Increased bleeding risk.",
):
    connection.execute(
        """
        INSERT INTO interaction_rules (
            ingredient_a_id, ingredient_b_id, relation, description,
            severity_if_sourced, source_name, source_url, source_record_id,
            version, review_status, active
        ) VALUES (?, ?, 'EFFECT', ?, ?, 'DDI Corpus', 'https://example.test/ddi',
                  ?, 'demo-v1', 'activated', ?)
        """,
        (
            _ingredient_id(connection, ingredient_a),
            _ingredient_id(connection, ingredient_b),
            description,
            severity,
            source_record_id,
            active,
        ),
    )
    connection.commit()


def test_uc25_builds_unique_active_ingredient_pairs(connection):
    auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "Warfarin")
    _add(medications, patient.patient_id, "Aspirin")
    discontinued = _add(medications, patient.patient_id, "Metformin")
    auth.logout()
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")
    medications.discontinue_medication(discontinued.patient_medication_id, "2026-02-01")
    auth.logout()
    auth.authenticate_patient("ada", "secret1")

    pairs = checker.build_active_ingredient_pairs(patient.patient_id)

    assert len(pairs) == 1
    names = {pairs[0].ingredient_a_name, pairs[0].ingredient_b_name}
    assert names == {"warfarin", "aspirin"}


def test_uc26_matches_rule_regardless_of_stored_order(connection):
    _auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "Aspirin")
    _insert_rule(connection, ingredient_a="aspirin", ingredient_b="warfarin")

    result = checker.check_interactions(patient.patient_id)

    assert len(result.findings) == 1
    assert result.findings[0].source_record_id == "pair-1"


def test_uc27_detects_configured_interaction_from_activated_rule(connection):
    _auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "Aspirin")
    _insert_rule(
        connection,
        ingredient_a="warfarin",
        ingredient_b="aspirin",
        severity="high",
    )

    result = checker.check_interactions(patient.patient_id)

    assert len(result.findings) == 1
    assert result.findings[0].description == "Increased bleeding risk."
    assert result.findings[0].severity_label == "high"


def test_inactive_rules_are_ignored(connection):
    _auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "Aspirin")
    _insert_rule(
        connection,
        ingredient_a="warfarin",
        ingredient_b="aspirin",
        active=0,
    )

    result = checker.check_interactions(patient.patient_id)

    assert result.findings == []
    assert result.unmatched_pairs[0].message == NO_MATCH_MESSAGE


def test_uc28_returns_no_match_without_unsupported_warning(connection):
    _auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Aspirin")
    _add(medications, patient.patient_id, "Metformin")

    result = checker.check_interactions(patient.patient_id)
    alert_count = connection.execute(
        "SELECT COUNT(*) AS total FROM safety_alerts"
    ).fetchone()["total"]

    assert result.findings == []
    assert len(result.unmatched_pairs) == 1
    assert result.unmatched_pairs[0].message == NO_MATCH_MESSAGE
    assert alert_count == 0


def test_uc29_prevents_duplicate_findings_for_the_same_pair(connection):
    _auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "Warfarin")
    _add(medications, patient.patient_id, "Aspirin")
    _insert_rule(
        connection,
        ingredient_a="warfarin",
        ingredient_b="aspirin",
        source_record_id="pair-1",
    )
    _insert_rule(
        connection,
        ingredient_a="aspirin",
        ingredient_b="warfarin",
        source_record_id="pair-2",
    )

    result = checker.check_interactions(patient.patient_id)

    assert len(result.findings) == 1
    assert result.findings[0].pair.key == result.pairs[0].key


def test_uc30_retains_interaction_evidence_and_provenance(connection):
    _auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "Aspirin")
    _insert_rule(connection, ingredient_a="warfarin", ingredient_b="aspirin")

    result = checker.check_interactions(patient.patient_id)
    finding = result.findings[0]
    stored = connection.execute(
        """
        SELECT rule_id, source_url, message
        FROM safety_alerts
        WHERE analysis_id = ?
        """,
        (result.analysis_id,),
    ).fetchone()
    history = connection.execute(
        "SELECT dataset_version, alert_count FROM analysis_history WHERE analysis_id = ?",
        (result.analysis_id,),
    ).fetchone()

    assert finding.rule_id >= 1
    assert finding.source_record_id == "pair-1"
    assert finding.source_url == "https://example.test/ddi"
    assert finding.dataset_version == "demo-v1"
    assert finding.severity_label == SEVERITY_NOT_SUPPLIED
    assert stored["rule_id"] == str(finding.rule_id)
    assert stored["source_url"] == finding.source_url
    assert "Coumadin" in stored["message"]
    assert history["alert_count"] == 1
    assert history["dataset_version"] == "demo-v1"


def test_inactive_or_unmapped_records_do_not_create_guessed_matches(connection):
    _auth, _patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Coumadin")
    _add(medications, patient.patient_id, "UnknownBrand")

    result = checker.check_interactions(patient.patient_id)

    assert result.findings == []
    assert result.pairs == []
    assert result.unmapped_products == ["UnknownBrand"]


def test_patient_cannot_screen_another_profile(connection):
    auth, patients, medications, checker, patient = _setup(connection)
    _add(medications, patient.patient_id, "Aspirin")
    other, _user = patients.register_patient(
        full_name="Other Patient",
        username="other",
        password="secret1",
        date_of_birth="1992-02-02",
    )

    with pytest.raises(PermissionError):
        checker.check_interactions(other.patient_id)
