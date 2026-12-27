"""Shared authorization and patient resolution for screening services."""

from __future__ import annotations

from typing import Optional

from src.database.audit_repository import AuditRepository
from src.exceptions import ValidationError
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
        self.audit_logs = AuditRepository(auth_service.connection)

    def resolve_patient_id(self, patient_id: Optional[int | str]) -> int:
        if patient_id is not None:
            resolved_id = validate_patient_id(patient_id)
        else:
            selected_id = self.auth_service.session.selected_patient_id
            if selected_id is None:
                raise ValidationError("Select a patient profile before screening.")
            resolved_id = selected_id
        self.authorize(resolved_id)
        self.patient_service.find_patient(resolved_id)
        return resolved_id

    def authorize(self, patient_id: int) -> None:
        user = self.auth_service.session.require_authenticated()
        if user.is_doctor:
            self.auth_service.enforce_role_access("run_safety_check")
            return
        self.auth_service.enforce_role_access("request_safety_check")
        if user.patient_id != patient_id:
            raise PermissionError("Patients can screen only their own profile.")

    def audit(self, action: str, patient_id: int) -> None:
        user = self.auth_service.session.current_user
        self.audit_logs.record(
            action,
            user_id=user.user_id if user else None,
            entity_type="patient",
            entity_id=patient_id,
        )
