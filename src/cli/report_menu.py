"""Console actions for safety reports, alert review, history, and audit."""

from __future__ import annotations

from src.cli.prompts import (
    prompt_user,
    resolve_own_patient_id,
    resolve_selected_or_searched_patient_id,
)
from src.exceptions import (
    AlertNotFoundError,
    AnalysisNotFoundError,
    PatientNotFoundError,
    ValidationError,
)
from src.models.safety_alert import (
    CATEGORY_DOSAGE,
    CATEGORY_DUPLICATE,
    CATEGORY_INTERACTION,
    SafetyAlert,
)
from src.models.screening_report import AnalysisSummary, AuditEntry, ScreeningReport
from src.services.patient_service import PatientService
from src.services.report_service import ReportService
from src.services.safety_analysis_service import SafetyAnalysisService

CATEGORY_TITLES = {
    CATEGORY_INTERACTION: "INTERACTION MATCHES",
    CATEGORY_DUPLICATE: "DUPLICATE INGREDIENTS",
    CATEGORY_DOSAGE: "DOSE CHECKS",
}


def run_own_safety_analysis(
    patients: PatientService, analysis: SafetyAnalysisService
) -> None:
    _run_analysis(analysis, resolve_own_patient_id(patients))


def run_selected_safety_analysis(
    patients: PatientService, analysis: SafetyAnalysisService
) -> None:
    patient_id = resolve_selected_or_searched_patient_id(patients)
    if patient_id is None:
        return
    _run_analysis(analysis, patient_id)


def view_own_history(patients: PatientService, reports: ReportService) -> None:
    _view_history(reports, resolve_own_patient_id(patients))


def view_selected_history(patients: PatientService, reports: ReportService) -> None:
    patient_id = resolve_selected_or_searched_patient_id(patients)
    if patient_id is None:
        return
    _view_history(reports, patient_id)


def review_alert(reports: ReportService) -> None:
    try:
        alert = reports.acknowledge_alert(prompt_user("Alert ID: "))
    except (ValidationError, AlertNotFoundError, PermissionError) as error:
        print(error)
        return
    print(f"Alert {alert.alert_id} acknowledged. Original finding preserved.")
    _print_alert(alert)


def record_review_note(reports: ReportService) -> None:
    try:
        alert = reports.record_review_note(
            prompt_user("Alert ID: "),
            prompt_user("Review note: "),
        )
    except (ValidationError, AlertNotFoundError, PermissionError) as error:
        print(error)
        return
    print(f"Review note saved for alert {alert.alert_id}. Medication list unchanged.")
    _print_alert(alert)


def view_audit_history(reports: ReportService) -> None:
    try:
        entries = reports.list_audit_history()
    except PermissionError as error:
        print(error)
        return
    if not entries:
        print("No audit records found.")
        return
    print("\n========== AUDIT HISTORY ==========")
    for entry in entries:
        _print_audit_entry(entry)


def print_stored_alert_ids(alerts: list[SafetyAlert]) -> None:
    if not alerts:
        return
    print("Stored alert IDs:")
    for alert in alerts:
        print(f"  {alert.alert_id} ({alert.category})")


def print_screening_report(report: ScreeningReport) -> None:
    analysis = report.analysis
    print(f"\nPATIENT ID: {analysis.patient_id}")
    print(f"SCREENING TIME: {analysis.analyzed_at}")
    print(f"ACTIVE MEDICINES SCREENED: {analysis.active_medication_count}")
    print(f"ANALYSIS ID: {analysis.analysis_id}")
    print(f"DATASET VERSION: {analysis.dataset_version or 'not supplied'}")
    print(f"ALERT COUNT: {analysis.alert_count}")

    if report.unmapped_products:
        print("Unmapped products excluded from rule matching:")
        for product_name in report.unmapped_products:
            print(f"  - {product_name}")

    grouped = report.grouped_alerts()
    for category, alerts in grouped.items():
        print(f"\n{CATEGORY_TITLES[category]}:")
        if not alerts:
            print("  (none)")
            continue
        for alert in alerts:
            _print_alert(alert)

    if report.dosage_items:
        print("\nDOSAGE EVALUATION:")
        for item in report.dosage_items:
            print(
                f"  {item.product_name}: {item.status} — {item.message}"
            )

    print(report.limitation_note)
    print("This report is a screening aid, not a diagnosis or prescribing instruction.")


def _run_analysis(analysis: SafetyAnalysisService, patient_id: int) -> None:
    try:
        report = analysis.run_safety_analysis(patient_id)
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return
    print_screening_report(report)


def _view_history(reports: ReportService, patient_id: int) -> None:
    try:
        history = reports.list_history(patient_id)
    except (ValidationError, PatientNotFoundError, PermissionError) as error:
        print(error)
        return
    if not history:
        print("No previous safety reports found.")
        return
    print("\n========== PREVIOUS SAFETY REPORTS ==========")
    for summary in history:
        _print_history_row(summary)
    analysis_id = prompt_user("Analysis ID to open (blank to cancel): ")
    if not analysis_id:
        return
    try:
        print_screening_report(reports.get_report(analysis_id))
    except (ValidationError, AnalysisNotFoundError, PermissionError) as error:
        print(error)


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
    print(f"  Review status: {alert.review_status or 'open'}")
    print(f"  Review note: {alert.review_note or 'none'}")


def _print_audit_entry(entry: AuditEntry) -> None:
    actor = entry.user_id if entry.user_id is not None else "system"
    print(
        f"[{entry.log_id}] {entry.created_at} | user={actor} | "
        f"{entry.action} | {entry.entity_type or '-'} {entry.entity_id or '-'}"
    )
