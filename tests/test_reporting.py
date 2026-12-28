import pytest

from src.data.loader import DatasetSeeder
from src.data.sources import DATASET_VERSION
from src.exceptions import AlertNotFoundError, ValidationError
from src.models.safety_alert import (
    CATEGORY_DOSAGE,
    CATEGORY_DUPLICATE,
    CATEGORY_INTERACTION,
    REVIEW_ACKNOWLEDGED,
    REVIEW_OPEN,
    SEVERITY_NOT_SUPPLIED,
)
from src.services.dosage_validator import DosageValidator
from src.services.duplicate_checker import DuplicateChecker
from src.services.interaction_checker import InteractionChecker
from src.services.report_service import ReportService
from src.services.safety_analysis_service import SafetyAnalysisService

from tests.helpers import (
    PATIENT_PASSWORD,
    FakeDDICorpus,
    FakeOpenFDA,
    FakeRxNorm,
    add_medication,
    count_rows,
    insert_dosage_rule,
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
        lipitor=("atorvastatin", "83367"),
    )


@pytest.fixture()
def analysis(auth, patients):
    return SafetyAnalysisService(
        auth,
        patients,
        InteractionChecker(auth, patients),
        DuplicateChecker(auth, patients),
        DosageValidator(auth, patients),
    )


@pytest.fixture()
def reports(auth, patients):
    return ReportService(auth, patients)


@pytest.fixture()
def seed_findings(connection, medications, patient):
    def seed(severity="high"):
        for product_name, dose_value in (
            ("Coumadin", "10"),
            ("Warfarin", "5"),
            ("Aspirin", "10"),
            ("Lipitor", "120"),
        ):
            add_medication(
                medications,
                patient.patient_id,
                product_name,
                dose_value=dose_value,
                dosage_form="tablet",
            )
        insert_interaction_rule(connection, severity=severity)
        insert_dosage_rule(connection)

    return seed


@pytest.fixture()
def report(seed_findings, analysis, patient):
    seed_findings()
    return analysis.run_safety_analysis(patient.patient_id)


@pytest.fixture()
def doctor_report(report, auth):
    switch_to_doctor(auth)
    return report


def test_uc40_stores_unique_traceable_alerts(report):
    alert_ids = [alert.alert_id for alert in report.alerts]
    interaction = report.alerts_for(CATEGORY_INTERACTION)[0]

    assert len(alert_ids) == 3
    assert len(set(alert_ids)) == 3
    assert "Coumadin" in interaction.message
    assert "Aspirin" in interaction.message
    assert interaction.rule_id
    assert interaction.source_url == "https://example.test/ddi"
    assert interaction.review_status == REVIEW_OPEN


def test_uc41_shows_severity_only_when_sourced(seed_findings, analysis, patient):
    seed_findings(severity=None)

    report = analysis.run_safety_analysis(patient.patient_id)

    for category in (CATEGORY_INTERACTION, CATEGORY_DUPLICATE):
        alert = report.alerts_for(category)[0]
        assert alert.severity is None
        assert alert.severity_label == SEVERITY_NOT_SUPPLIED


def test_uc41_keeps_source_supplied_severity(report):
    interaction = report.alerts_for(CATEGORY_INTERACTION)[0]

    assert interaction.severity == "high"
    assert interaction.severity_label == "high"
    assert report.sorted_alerts()[0].alert_id == interaction.alert_id


def test_uc42_groups_findings_by_safety_category(report):
    grouped = report.grouped_alerts()

    for category in (CATEGORY_INTERACTION, CATEGORY_DUPLICATE, CATEGORY_DOSAGE):
        assert [alert.category for alert in grouped[category]] == [category]


def test_uc43_doctor_acknowledges_alert_and_preserves_finding(doctor_report, reports):
    original = doctor_report.alerts[0]

    updated = reports.acknowledge_alert(original.alert_id)

    assert updated.review_status == REVIEW_ACKNOWLEDGED
    assert updated.message == original.message
    assert updated.rule_id == original.rule_id
    assert updated.source_url == original.source_url
    assert updated.category == original.category


def test_uc43_patient_cannot_acknowledge_alert(report, reports):
    with pytest.raises(PermissionError):
        reports.acknowledge_alert(report.alerts[0].alert_id)


def test_uc44_review_note_does_not_change_medications(
    doctor_report, reports, medications, patient
):
    before = medications.list_medication_history(patient.patient_id)

    updated = reports.record_review_note(
        doctor_report.alerts[0].alert_id, "Discussed with patient."
    )

    assert updated.review_note == "Discussed with patient."
    assert updated.message
    assert medications.list_medication_history(patient.patient_id) == before


def test_uc44_rejects_blank_review_note(doctor_report, reports):
    with pytest.raises(ValidationError):
        reports.record_review_note(doctor_report.alerts[0].alert_id, "   ")


def test_uc45_summary_includes_patient_time_findings_and_limitations(report, patient):
    assert report.analysis.patient_id == patient.patient_id
    assert report.analysis.analyzed_at
    assert report.analysis.active_medication_count == 4
    assert report.analysis.alert_count == 3
    assert report.alerts
    assert all(alert.rule_id for alert in report.alerts)
    assert report.limitation_note.startswith("Absence of an alert")
    assert any(item.record.product_name == "Lipitor" for item in report.dosage_items)


def test_uc46_retrieves_prior_analysis_with_findings_and_version(
    report, reports, patient
):
    history = reports.list_history(patient.patient_id)
    retrieved = reports.get_report(report.analysis.analysis_id)

    assert history[0].analysis_id == report.analysis.analysis_id
    assert retrieved.analysis.dataset_version == report.analysis.dataset_version
    assert retrieved.analysis.analyzed_at == report.analysis.analyzed_at
    assert {alert.alert_id for alert in retrieved.alerts} == {
        alert.alert_id for alert in report.alerts
    }


def test_uc46_patient_cannot_open_another_patients_report(
    report, reports, auth, patients
):
    auth.logout()
    register_patient(patients, "other")
    auth.authenticate_patient("other", PATIENT_PASSWORD)

    with pytest.raises(PermissionError):
        reports.get_report(report.analysis.analysis_id)


def test_uc47_records_screening_review_and_dataset_import(
    connection, doctor_report, reports
):
    reports.acknowledge_alert(doctor_report.alerts[0].alert_id)
    DatasetSeeder(
        connection,
        rxnorm=FakeRxNorm(),
        openfda=FakeOpenFDA(),
        ddi_corpus=FakeDDICorpus(),
    ).seed(ddi_sample_size=1)

    history = reports.list_audit_history()
    actions = {entry.action for entry in history}
    source = connection.execute(
        """
        SELECT dataset_version, retrieved_at, license_note
        FROM dataset_sources
        LIMIT 1
        """
    ).fetchone()

    assert {"run_safety_analysis", "acknowledge_alert", "seed_datasets"} <= actions
    assert source["dataset_version"] == DATASET_VERSION
    assert source["retrieved_at"]
    assert source["license_note"]
    assert history[0].created_at


def test_combined_analysis_stores_one_history_row(connection, report):
    assert count_rows(connection, "analysis_history") == 1
    assert report.analysis.alert_count == len(report.alerts)


def test_failed_combined_analysis_is_rolled_back(
    connection, seed_findings, analysis, patient, monkeypatch
):
    seed_findings()

    def fail_audit(action, patient_id):
        raise RuntimeError("audit failed")

    monkeypatch.setattr(analysis.access, "audit", fail_audit)

    with pytest.raises(RuntimeError):
        analysis.run_safety_analysis(patient.patient_id)

    assert count_rows(connection, "analysis_history") == 0
    assert count_rows(connection, "safety_alerts") == 0


def test_missing_alert_raises_not_found(auth, reports):
    switch_to_doctor(auth)

    with pytest.raises(AlertNotFoundError):
        reports.acknowledge_alert(999)
