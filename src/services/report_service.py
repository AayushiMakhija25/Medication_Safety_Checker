"""Alert review, screening history, and audit history."""

from __future__ import annotations

from src.database.analysis_repository import AnalysisRepository
from src.database.audit_repository import AuditRepository
from src.exceptions import AlertNotFoundError, AnalysisNotFoundError, ValidationError
from src.models.safety_alert import REVIEW_ACKNOWLEDGED, SafetyAlert
from src.models.screening_report import AnalysisSummary, AuditEntry, ScreeningReport
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.utils.app_logging import get_logger
from src.utils.validators import validate_record_id

MAX_REVIEW_NOTE_LENGTH = 500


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
        analysis = self._require_analysis(analysis_id)
        self._authorize_report_access(analysis.patient_id)
        return ScreeningReport(
            analysis=analysis,
            alerts=self.analyses.list_alerts_for_analysis(analysis.analysis_id),
        )

    def list_history(self, patient_id: int | str) -> list[AnalysisSummary]:
        resolved_id = self._authorized_patient_id(patient_id)
        return self.analyses.list_analyses_for_patient(resolved_id)

    def acknowledge_alert(self, alert_id: int | str) -> SafetyAlert:
        self.auth_service.enforce_role_access("review_alerts")
        alert = self._require_alert(alert_id)
        analysis = self._require_analysis(alert.analysis_id)
        self._authorize_report_access(analysis.patient_id)
        self.analyses.acknowledge_alert(alert.alert_id)
        self._audit("acknowledge_alert", alert.alert_id)
        self.connection.commit()
        get_logger().info("Alert %s acknowledged.", alert.alert_id)
        updated = self._require_alert(alert.alert_id)
        if updated.review_status != REVIEW_ACKNOWLEDGED:
            raise ValidationError("Alert acknowledgement could not be saved.")
        return updated

    def record_review_note(self, alert_id: int | str, review_note: str) -> SafetyAlert:
        self.auth_service.enforce_role_access("review_alerts")
        alert = self._require_alert(alert_id)
        analysis = self._require_analysis(alert.analysis_id)
        self._authorize_report_access(analysis.patient_id)
        cleaned = _validated_review_note(review_note)
        self.analyses.record_review_note(alert.alert_id, cleaned)
        self._audit("record_review_note", alert.alert_id)
        self.connection.commit()
        get_logger().info("Review note stored for alert %s.", alert.alert_id)
        return self._require_alert(alert.alert_id)

    def list_audit_history(self) -> list[AuditEntry]:
        self.auth_service.enforce_role_access("view_audit_history")
        return self.audit_logs.list_recent()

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

    def _authorized_patient_id(self, patient_id: int | str) -> int:
        patient = self.patient_service.find_patient(patient_id)
        self._authorize_report_access(patient.patient_id)
        return patient.patient_id

    def _authorize_report_access(self, patient_id: int) -> None:
        user = self.auth_service.session.require_authenticated()
        if user.is_doctor:
            self.auth_service.enforce_role_access("view_alerts")
            return
        self.auth_service.enforce_role_access("view_own_reports")
        if user.patient_id != patient_id:
            raise PermissionError("Patients can view only their own safety reports.")

    def _audit(self, action: str, alert_id: int) -> None:
        user = self.auth_service.session.current_user
        self.audit_logs.record(
            action,
            user_id=user.user_id if user else None,
            entity_type="safety_alert",
            entity_id=alert_id,
        )


def _validated_review_note(review_note: str) -> str:
    cleaned = (review_note or "").strip()
    if not cleaned:
        raise ValidationError("Review note is required.")
    if len(cleaned) > MAX_REVIEW_NOTE_LENGTH:
        raise ValidationError(
            f"Review note must be {MAX_REVIEW_NOTE_LENGTH} characters or fewer."
        )
    return cleaned
