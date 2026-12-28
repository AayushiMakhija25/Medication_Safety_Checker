"""Console actions for safety reports, alert review, history, and audit."""

from __future__ import annotations

from src.cli.check_runner import print_unmapped_products
from src.cli.prompts import (
    prompt_user,
    reported_errors,
    resolve_selected_or_searched_patient_id,
)
from src.models.safety_alert import (
    CATEGORY_DOSAGE,
    CATEGORY_DUPLICATE,
    CATEGORY_INTERACTION,
    REVIEW_OPEN,
    SafetyAlert,
)
from src.models.screening_report import AnalysisSummary, AuditEntry, ScreeningReport
from src.services.patient_service import PatientService
from src.services.report_service import ReportService

CATEGORY_TITLES = {
    CATEGORY_INTERACTION: "INTERACTION MATCHES",
    CATEGORY_DUPLICATE: "DUPLICATE INGREDIENTS",
    CATEGORY_DOSAGE: "DOSE CHECKS",
}


def view_own_history(patients: PatientService, reports: ReportService) -> None:
    _view_history(reports, patients.own_patient_id())


def view_selected_history(patients: PatientService, reports: ReportService) -> None:
    patient_id = resolve_selected_or_searched_patient_id(patients)
    if patient_id is None:
        return
    _view_history(reports, patient_id)


def acknowledge_alert(reports: ReportService) -> None:
    with reported_errors():
        alert = reports.acknowledge_alert(prompt_user("Alert ID: "))
        print(f"Alert {alert.alert_id} acknowledged. Original finding preserved.")
        _print_alert(alert)


def record_review_note(reports: ReportService) -> None:
    with reported_errors():
        alert = reports.record_review_note(
            prompt_user("Alert ID: "),
            prompt_user("Review note: "),
        )
        print(
            f"Review note saved for alert {alert.alert_id}. Medication list unchanged."
        )
        _print_alert(alert)


def view_audit_history(reports: ReportService) -> None:
    with reported_errors():
        entries = reports.list_audit_history()
        if not entries:
            print("No audit records found.")
            return
        print("\n========== AUDIT HISTORY ==========")
        for entry in entries:
            _print_audit_entry(entry)


def print_screening_report(report: ScreeningReport) -> None:
    analysis = report.analysis
    print(f"\nPATIENT ID: {analysis.patient_id}")
    print(f"SCREENING TIME: {analysis.analyzed_at}")
    print(f"ACTIVE MEDICINES SCREENED: {analysis.active_medication_count}")
    print(f"ANALYSIS ID: {analysis.analysis_id}")
    print(f"DATASET VERSION: {analysis.dataset_version or 'not supplied'}")
    print(f"ALERT COUNT: {analysis.alert_count}")

    print_unmapped_products(report.unmapped_products, "rule matching")
    for category, alerts in report.grouped_alerts().items():
        _print_category(category, alerts)

    if report.dosage_items:
        print("\nDOSAGE EVALUATION:")
        for item in report.dosage_items:
            print(f"  {item.record.product_name}: {item.status} — {item.message}")

    print(report.limitation_note)
    print("This report is a screening aid, not a diagnosis or prescribing instruction.")


def _view_history(reports: ReportService, patient_id: int) -> None:
    with reported_errors():
        history = reports.list_history(patient_id)
        if not history:
            print("No previous safety reports found.")
            return
        print("\n========== PREVIOUS SAFETY REPORTS ==========")
        for summary in history:
            _print_history_row(summary)
        analysis_id = prompt_user("Analysis ID to open (blank to cancel): ")
        if analysis_id:
            print_screening_report(reports.get_report(analysis_id))


def _print_category(category: str, alerts: list[SafetyAlert]) -> None:
    print(f"\n{CATEGORY_TITLES[category]}:")
    if not alerts:
        print("  (none)")
    for alert in alerts:
        _print_alert(alert)


def _print_history_row(summary: AnalysisSummary) -> None:
    print(
        f"[{summary.analysis_id}] {summary.analyzed_at} | "
        f"alerts={summary.alert_count} | version={summary.dataset_version or 'n/a'}"
    )


def _print_alert(alert: SafetyAlert) -> None:
    print(f"  Alert ID: {alert.alert_id}")
    print(f"  Category: {alert.category}")
    print(f"  Rule ID: {alert.rule_id or 'not supplied'}")
    print(f"  Reason: {alert.message}")
    print(f"  Source: {alert.source_url or 'not supplied'}")
    print(f"  Severity: {alert.severity_label}")
    print(f"  Review status: {alert.review_status or REVIEW_OPEN}")
    print(f"  Review note: {alert.review_note or 'none'}")


def _print_audit_entry(entry: AuditEntry) -> None:
    actor = entry.user_id if entry.user_id is not None else "system"
    print(
        f"[{entry.log_id}] {entry.created_at} | user={actor} | "
        f"{entry.action} | {entry.entity_type or '-'} {entry.entity_id or '-'}"
    )
