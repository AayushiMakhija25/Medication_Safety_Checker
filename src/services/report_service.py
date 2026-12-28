"""Alert review, screening history, and audit history."""

from __future__ import annotations

from src.database.analysis_repository import AnalysisRepository
from src.database.audit_repository import AuditRepository
from src.exceptions import AlertNotFoundError, AnalysisNotFoundError
from src.models.safety_alert import SafetyAlert
from src.models.screening_report import AnalysisSummary, AuditEntry, ScreeningReport
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.utils.app_logging import get_logger
from src.utils.validators import (
    validate_patient_id,
    validate_record_id,
    validate_review_note,
)


class ReportService:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.auth_service = auth_service
        self.patient_service = patient_service
        self.connection = auth_service.connection
        self.analyses = AnalysisRepository(self.connection)
        self.audit_logs = AuditRepository(self.connection)

    def get_report(self, analysis_id: int | str) -> ScreeningReport:
        self.auth_service.session.require_authenticated()
        analysis = self._require_analysis(analysis_id)
        self._authorize_report_access(analysis.patient_id)
        return ScreeningReport(
            analysis=analysis,
            alerts=self.analyses.list_alerts_for_analysis(analysis.analysis_id),
        )

    def list_history(self, patient_id: int | str) -> list[AnalysisSummary]:
        resolved_id = validate_patient_id(patient_id)
        self._authorize_report_access(resolved_id)
        self.patient_service.require_patient(resolved_id)
        return self.analyses.list_analyses_for_patient(resolved_id)

    def acknowledge_alert(self, alert_id: int | str) -> SafetyAlert:
        alert = self._reviewable_alert(alert_id)
        with self.connection:
            self.analyses.acknowledge_alert(alert.alert_id)
            self._audit("acknowledge_alert", alert.alert_id)
        get_logger().info("Alert %s acknowledged.", alert.alert_id)
        return self._require_alert(alert.alert_id)

    def record_review_note(self, alert_id: int | str, review_note: str) -> SafetyAlert:
        alert = self._reviewable_alert(alert_id)
        cleaned = validate_review_note(review_note)
        with self.connection:
            self.analyses.record_review_note(alert.alert_id, cleaned)
            self._audit("record_review_note", alert.alert_id)
        get_logger().info("Review note stored for alert %s.", alert.alert_id)
        return self._require_alert(alert.alert_id)

    def list_audit_history(self) -> list[AuditEntry]:
        self.auth_service.enforce_role_access("view_audit_history")
        return self.audit_logs.list_recent()

    def _reviewable_alert(self, alert_id: int | str) -> SafetyAlert:
        self.auth_service.enforce_role_access("review_alerts")
        alert = self._require_alert(alert_id)
        analysis = self._require_analysis(alert.analysis_id)
        self._authorize_report_access(analysis.patient_id)
        return alert

    def _require_analysis(self, analysis_id: int | str) -> AnalysisSummary:
        parsed = validate_record_id(analysis_id, "Analysis ID")
        analysis = self.analyses.find_analysis(parsed)
        if analysis is None:
            raise AnalysisNotFoundError(f"No screening analysis found for ID {parsed}.")
        return analysis

    def _require_alert(self, alert_id: int | str) -> SafetyAlert:
        parsed = validate_record_id(alert_id, "Alert ID")
        alert = self.analyses.find_alert(parsed)
        if alert is None:
            raise AlertNotFoundError(f"No safety alert found for ID {parsed}.")
        return alert

    def _authorize_report_access(self, patient_id: int) -> None:
        self.auth_service.authorize_patient_access(
            patient_id,
            doctor_action="view_alerts",
            own_action="view_own_reports",
            denied_message="Patients can view only their own safety reports.",
        )

    def _audit(self, action: str, alert_id: int) -> None:
        user = self.auth_service.session.require_authenticated()
        self.audit_logs.record(
            action,
            user_id=user.user_id,
            entity_type="safety_alert",
            entity_id=alert_id,
        )
