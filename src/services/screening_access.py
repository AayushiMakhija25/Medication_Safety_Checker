"""Shared authorization and patient resolution for screening services."""

from __future__ import annotations

from typing import Optional

from src.database.audit_repository import AuditRepository
from src.exceptions import ValidationError
from src.models.patient import Patient
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.utils.validators import validate_patient_id


class ScreeningAccess:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
    ):
        self.auth_service = auth_service
        self.patient_service = patient_service
        self.connection = auth_service.connection
        self.audit_logs = AuditRepository(self.connection)

    def resolve_patient_id(self, patient_id: Optional[int | str]) -> int:
        return self.resolve_patient(patient_id).patient_id

    def resolve_patient(self, patient_id: Optional[int | str]) -> Patient:
        resolved_id = self._requested_patient_id(patient_id)
        self.auth_service.authorize_patient_access(
            resolved_id,
            doctor_action="run_safety_check",
            own_action="request_safety_check",
            denied_message="Patients can screen only their own profile.",
        )
        return self.patient_service.require_patient(resolved_id)

    def audit(self, action: str, patient_id: int) -> None:
        user = self.auth_service.session.require_authenticated()
        self.audit_logs.record(
            action,
            user_id=user.user_id,
            entity_type="patient",
            entity_id=patient_id,
        )

    def _requested_patient_id(self, patient_id: Optional[int | str]) -> int:
        if patient_id is not None:
            return validate_patient_id(patient_id)
        selected_id = self.auth_service.session.selected_patient_id
        if selected_id is None:
            raise ValidationError("Select a patient profile before screening.")
        return selected_id
