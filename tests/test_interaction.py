import pytest

from src.models.interaction import NO_MATCH_MESSAGE
from src.models.safety_alert import SEVERITY_NOT_SUPPLIED
from src.services.interaction_checker import InteractionChecker

from tests.helpers import (
    PATIENT_PASSWORD,
    add_medication,
    count_rows,
    insert_interaction_rule,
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
        aspirin=("aspirin", "1191"),
        glucophage=("metformin", "6809"),
        metformin=("metformin", "6809"),
    )


@pytest.fixture()
def checker(auth, patients):
    return InteractionChecker(auth, patients)


@pytest.fixture()
def add(medications, patient):
    return lambda product_name: add_medication(
        medications, patient.patient_id, product_name
    )


def test_uc25_builds_unique_active_ingredient_pairs(
    auth, medications, checker, patient, add
):
    add("Coumadin")
    add("Warfarin")
    add("Aspirin")
    discontinued = add("Metformin")
    switch_to_doctor(auth)
    medications.discontinue_medication(discontinued.patient_medication_id, "2026-02-01")
    auth.logout()
    auth.authenticate_patient("ada", PATIENT_PASSWORD)

    pairs = checker.build_active_ingredient_pairs(patient.patient_id)

    assert len(pairs) == 1
    names = {pairs[0].ingredient_a_name, pairs[0].ingredient_b_name}
    assert names == {"warfarin", "aspirin"}


def test_uc26_matches_rule_regardless_of_stored_order(
    connection, checker, patient, add
):
    add("Coumadin")
    add("Aspirin")
    insert_interaction_rule(connection, ingredient_a="aspirin", ingredient_b="warfarin")

    result = checker.check_interactions(patient.patient_id)

    assert len(result.findings) == 1
    assert result.findings[0].rule.source_record_id == "pair-1"


def test_uc27_detects_configured_interaction_from_activated_rule(
    connection, checker, patient, add
):
    add("Coumadin")
    add("Aspirin")
    insert_interaction_rule(connection, severity="high")

    result = checker.check_interactions(patient.patient_id)

    assert len(result.findings) == 1
    assert result.findings[0].reason == "Increased bleeding risk."
    assert result.findings[0].severity_label == "high"


def test_inactive_rules_are_ignored(connection, checker, patient, add):
    add("Coumadin")
    add("Aspirin")
    insert_interaction_rule(connection, active=0)

    result = checker.check_interactions(patient.patient_id)

    assert result.findings == []
    assert result.unmatched_pairs[0].message == NO_MATCH_MESSAGE


def test_uc28_returns_no_match_without_unsupported_warning(
    connection, checker, patient, add
):
    add("Aspirin")
    add("Metformin")

    result = checker.check_interactions(patient.patient_id)

    assert result.findings == []
    assert len(result.unmatched_pairs) == 1
    assert result.unmatched_pairs[0].message == NO_MATCH_MESSAGE
    assert count_rows(connection, "safety_alerts") == 0


def test_uc29_prevents_duplicate_findings_for_the_same_pair(
    connection, checker, patient, add
):
    add("Coumadin")
    add("Warfarin")
    add("Aspirin")
    insert_interaction_rule(connection, source_record_id="pair-1")
    insert_interaction_rule(
        connection,
        ingredient_a="aspirin",
        ingredient_b="warfarin",
        source_record_id="pair-2",
    )

    result = checker.check_interactions(patient.patient_id)

    assert len(result.findings) == 1
    assert result.findings[0].pair.key == result.pairs[0].key


def test_uc30_retains_interaction_evidence_and_provenance(
    connection, checker, patient, add
):
    add("Coumadin")
    add("Aspirin")
    insert_interaction_rule(connection)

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

    assert finding.rule.rule_id >= 1
    assert finding.rule.source_record_id == "pair-1"
    assert finding.rule.source_url == "https://example.test/ddi"
    assert finding.rule.version == "demo-v1"
    assert finding.severity_label == SEVERITY_NOT_SUPPLIED
    assert stored["rule_id"] == str(finding.rule.rule_id)
    assert stored["source_url"] == finding.rule.source_url
    assert "Coumadin" in stored["message"]
    assert "Source record: pair-1." in stored["message"]
    assert "Dataset version: demo-v1." in stored["message"]
    assert history["alert_count"] == 1
    assert history["dataset_version"] == "demo-v1"


def test_failed_save_rolls_back_the_check(
    connection, checker, patient, add, monkeypatch
):
    add("Coumadin")
    add("Aspirin")
    insert_interaction_rule(connection)

    def fail_audit(action, patient_id):
        raise RuntimeError("audit failed")

    monkeypatch.setattr(checker.access, "audit", fail_audit)

    with pytest.raises(RuntimeError):
        checker.check_interactions(patient.patient_id)

    assert count_rows(connection, "analysis_history") == 0
    assert count_rows(connection, "safety_alerts") == 0


def test_inactive_or_unmapped_records_do_not_create_guessed_matches(
    checker, patient, add
):
    add("Coumadin")
    add("UnknownBrand")

    result = checker.check_interactions(patient.patient_id)

    assert result.findings == []
    assert result.pairs == []
    assert result.unmapped_products == ["UnknownBrand"]


def test_patient_cannot_screen_another_profile(patients, checker, add):
    add("Aspirin")
    other = register_patient(patients, "other")

    with pytest.raises(PermissionError):
        checker.check_interactions(other.patient_id)
