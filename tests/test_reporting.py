import pytest

from src.data.loader import DatasetSeeder
from src.data.sources import DATASET_VERSION
from src.exceptions import AlertNotFoundError, ValidationError
from src.models.interaction import SEVERITY_NOT_SUPPLIED
from src.models.safety_alert import (
    CATEGORY_DOSAGE,
    CATEGORY_DUPLICATE,
    CATEGORY_INTERACTION,
    REVIEW_ACKNOWLEDGED,
    REVIEW_OPEN,
)
from src.services.auth_service import AuthService
from src.services.dosage_validator import DosageValidator
from src.services.duplicate_checker import DuplicateChecker
from src.services.interaction_checker import InteractionChecker
from src.services.medication_service import MedicationService
from src.services.patient_service import PatientService
from src.services.report_service import ReportService
from src.services.safety_analysis_service import SafetyAnalysisService

from tests.helpers import FakeDDICorpus, FakeOpenFDA, FakeRxNorm, identities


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
                lipitor=("atorvastatin", "83367"),
            )
        ),
    )
    interactions = InteractionChecker(auth, patients)
    duplicates = DuplicateChecker(auth, patients)
    dosages = DosageValidator(auth, patients)
    analysis = SafetyAnalysisService(
        auth, patients, interactions, duplicates, dosages
    )
    reports = ReportService(auth, patients)
    patient, _user = patients.register_patient(
        full_name="Ada Patient",
        username="ada",
        password="secret1",
        date_of_birth="1990-01-01",
        sex="female",
    )
    auth.authenticate_patient("ada", "secret1")
    return auth, patients, medications, analysis, reports, patient


def _add(medications, patient_id, product_name, dose_value="10", **overrides):
    payload = {
        "patient_id": patient_id,
        "product_name": product_name,
        "dose_value": dose_value,
        "dose_unit": "mg",
        "frequency": "once daily",
        "route": "oral",
        "start_date": "2026-01-01",
        "prescriber": "Dr. Shah",
        "dosage_form": "tablet",
    }
    payload.update(overrides)
    return medications.add_medication(**payload)


def _ingredient_id(connection, name: str) -> int:
    row = connection.execute(
        "SELECT ingredient_id FROM ingredients WHERE lower(name) = lower(?)",
        (name,),
    ).fetchone()
    return row["ingredient_id"]


def _insert_interaction_rule(connection, severity: str | None = "high"):
    connection.execute(
        """
        INSERT INTO interaction_rules (
            ingredient_a_id, ingredient_b_id, relation, description,
            severity_if_sourced, source_name, source_url, source_record_id,
            version, review_status, active
        ) VALUES (?, ?, 'EFFECT', 'Increased bleeding risk.', ?, 'DDI Corpus',
                  'https://example.test/ddi', 'pair-1', 'demo-v1', 'activated', 1)
        """,
        (
            _ingredient_id(connection, "warfarin"),
            _ingredient_id(connection, "aspirin"),
            severity,
        ),
    )
    connection.commit()


def _insert_dosage_rule(connection):
    connection.execute(
        """
        INSERT INTO dosage_rules (
            ingredient_id, formulation, route, population_scope,
            min_value, max_value, unit, source_url, reviewed_by, review_date, active
        ) VALUES (?, 'tablet', 'oral', 'adult', 10, 80, 'mg',
                  'https://example.test/atorvastatin-dose', 'demo', '2026-01-01', 1)
        """,
        (_ingredient_id(connection, "atorvastatin"),),
    )
    connection.commit()


def _seed_mixed_findings(connection, medications, patient_id, *, severity="high"):
    _add(medications, patient_id, "Coumadin")
    _add(medications, patient_id, "Warfarin", dose_value="5")
    _add(medications, patient_id, "Aspirin")
    _add(medications, patient_id, "Lipitor", dose_value="120")
    _insert_interaction_rule(connection, severity=severity)
    _insert_dosage_rule(connection)


def _as_doctor(auth):
    auth.logout()
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")


def test_uc40_stores_unique_traceable_alerts(connection):
    _auth, _patients, medications, analysis, _reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)

    report = analysis.run_safety_analysis(patient.patient_id)
    alert_ids = [alert.alert_id for alert in report.alerts]

    assert len(alert_ids) == 3
    assert len(set(alert_ids)) == 3
    interaction = next(
        alert for alert in report.alerts if alert.category == CATEGORY_INTERACTION
    )
    assert "Coumadin" in interaction.message
    assert "Aspirin" in interaction.message
    assert interaction.rule_id
    assert interaction.source_url == "https://example.test/ddi"
    assert interaction.review_status == REVIEW_OPEN


def test_uc41_shows_severity_only_when_sourced(connection):
    _auth, _patients, medications, analysis, _reports, patient = _setup(connection)
    _seed_mixed_findings(
        connection, medications, patient.patient_id, severity=None
    )

    report = analysis.run_safety_analysis(patient.patient_id)
    interaction = next(
        alert for alert in report.alerts if alert.category == CATEGORY_INTERACTION
    )
    duplicate = next(
        alert for alert in report.alerts if alert.category == CATEGORY_DUPLICATE
    )

    assert interaction.severity is None
    assert interaction.severity_label == SEVERITY_NOT_SUPPLIED
    assert duplicate.severity is None
    assert duplicate.severity_label == SEVERITY_NOT_SUPPLIED


def test_uc41_keeps_source_supplied_severity(connection):
    _auth, _patients, medications, analysis, _reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id, severity="high")

    report = analysis.run_safety_analysis(patient.patient_id)
    interaction = next(
        alert for alert in report.alerts if alert.category == CATEGORY_INTERACTION
    )

    assert interaction.severity == "high"
    assert interaction.severity_label == "high"
    assert report.sorted_alerts()[0].alert_id == interaction.alert_id


def test_uc42_groups_findings_by_safety_category(connection):
    _auth, _patients, medications, analysis, _reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)

    grouped = analysis.run_safety_analysis(patient.patient_id).grouped_alerts()

    assert [alert.category for alert in grouped[CATEGORY_INTERACTION]] == [
        CATEGORY_INTERACTION
    ]
    assert [alert.category for alert in grouped[CATEGORY_DUPLICATE]] == [
        CATEGORY_DUPLICATE
    ]
    assert [alert.category for alert in grouped[CATEGORY_DOSAGE]] == [CATEGORY_DOSAGE]


def test_uc43_doctor_acknowledges_alert_and_preserves_finding(connection):
    auth, _patients, medications, analysis, reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    original = analysis.run_safety_analysis(patient.patient_id).alerts[0]
    _as_doctor(auth)

    updated = reports.acknowledge_alert(original.alert_id)

    assert updated.review_status == REVIEW_ACKNOWLEDGED
    assert updated.message == original.message
    assert updated.rule_id == original.rule_id
    assert updated.source_url == original.source_url
    assert updated.category == original.category


def test_uc43_patient_cannot_acknowledge_alert(connection):
    _auth, _patients, medications, analysis, reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    alert_id = analysis.run_safety_analysis(patient.patient_id).alerts[0].alert_id

    with pytest.raises(PermissionError):
        reports.acknowledge_alert(alert_id)


def test_uc44_review_note_does_not_change_medications(connection):
    auth, _patients, medications, analysis, reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    alert_id = analysis.run_safety_analysis(patient.patient_id).alerts[0].alert_id
    before = medications.list_medication_history(patient.patient_id)
    _as_doctor(auth)

    updated = reports.record_review_note(alert_id, "Discussed with patient.")
    after = medications.list_medication_history(patient.patient_id)

    assert updated.review_note == "Discussed with patient."
    assert updated.message
    assert [record.patient_medication_id for record in before] == [
        record.patient_medication_id for record in after
    ]
    assert [record.status for record in before] == [record.status for record in after]


def test_uc44_rejects_blank_review_note(connection):
    auth, _patients, medications, analysis, reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    alert_id = analysis.run_safety_analysis(patient.patient_id).alerts[0].alert_id
    _as_doctor(auth)

    with pytest.raises(ValidationError):
        reports.record_review_note(alert_id, "   ")


def test_uc45_summary_includes_patient_time_findings_and_limitations(connection):
    _auth, _patients, medications, analysis, _reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)

    report = analysis.run_safety_analysis(patient.patient_id)

    assert report.analysis.patient_id == patient.patient_id
    assert report.analysis.analyzed_at
    assert report.analysis.active_medication_count == 4
    assert report.analysis.alert_count == 3
    assert report.alerts
    assert all(alert.rule_id for alert in report.alerts)
    assert report.limitation_note.startswith("Absence of an alert")
    assert any(item.product_name == "Lipitor" for item in report.dosage_items)


def test_uc46_retrieves_prior_analysis_with_findings_and_version(connection):
    _auth, _patients, medications, analysis, reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    stored = analysis.run_safety_analysis(patient.patient_id)

    history = reports.list_history(patient.patient_id)
    retrieved = reports.get_report(stored.analysis.analysis_id)

    assert history[0].analysis_id == stored.analysis.analysis_id
    assert retrieved.analysis.dataset_version == stored.analysis.dataset_version
    assert retrieved.analysis.analyzed_at == stored.analysis.analyzed_at
    assert {alert.alert_id for alert in retrieved.alerts} == {
        alert.alert_id for alert in stored.alerts
    }


def test_uc46_patient_cannot_open_another_patients_report(connection):
    auth, patients, medications, analysis, reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    analysis_id = analysis.run_safety_analysis(patient.patient_id).analysis.analysis_id
    auth.logout()
    patients.register_patient(
        full_name="Other Patient",
        username="other",
        password="secret1",
        date_of_birth="1992-02-02",
    )
    auth.authenticate_patient("other", "secret1")

    with pytest.raises(PermissionError):
        reports.get_report(analysis_id)


def test_uc47_records_screening_review_and_dataset_import(connection):
    auth, _patients, medications, analysis, reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    report = analysis.run_safety_analysis(patient.patient_id)
    _as_doctor(auth)
    reports.acknowledge_alert(report.alerts[0].alert_id)
    DatasetSeeder(
        connection,
        rxnorm=FakeRxNorm(),
        openfda=FakeOpenFDA(),
        ddi_corpus=FakeDDICorpus(),
    ).seed(ddi_sample_size=1)

    actions = {
        row["action"]
        for row in connection.execute("SELECT action FROM audit_logs").fetchall()
    }
    source = connection.execute(
        """
        SELECT dataset_version, retrieved_at, license_note
        FROM dataset_sources
        LIMIT 1
        """
    ).fetchone()
    history = reports.list_audit_history()

    assert "run_safety_analysis" in actions
    assert "acknowledge_alert" in actions
    assert "seed_datasets" in actions
    assert source["dataset_version"] == DATASET_VERSION
    assert source["retrieved_at"]
    assert source["license_note"]
    assert history
    assert history[0].created_at


def test_combined_analysis_stores_one_history_row(connection):
    _auth, _patients, medications, analysis, _reports, patient = _setup(connection)
    _seed_mixed_findings(connection, medications, patient.patient_id)
    before = connection.execute(
        "SELECT COUNT(*) AS total FROM analysis_history"
    ).fetchone()["total"]

    report = analysis.run_safety_analysis(patient.patient_id)
    after = connection.execute(
        "SELECT COUNT(*) AS total FROM analysis_history"
    ).fetchone()["total"]

    assert after == before + 1
    assert report.analysis.alert_count == len(report.alerts)


def test_missing_alert_raises_not_found(connection):
    auth, _patients, _medications, _analysis, reports, _patient = _setup(connection)
    _as_doctor(auth)

    with pytest.raises(AlertNotFoundError):
        reports.acknowledge_alert(999)
