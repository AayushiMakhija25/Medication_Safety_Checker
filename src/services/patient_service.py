"""Patient registration and lookup."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from src.database.audit_repository import AuditRepository
from src.database.db_connection import get_connection
from src.database.patient_repository import PatientRepository
from src.models.patient import Patient
from src.models.user import ROLE_PATIENT, User
from src.services.auth_service import AuthService
from src.utils.validators import validate_full_name


class PatientService:
    def __init__(
        self,
        connection: Optional[sqlite3.Connection] = None,
        auth_service: Optional[AuthService] = None,
    ):
        self._owns_connection = connection is None and auth_service is None
        self.auth_service = auth_service or AuthService(connection)
        self.connection = self.auth_service.connection
        self.patients = PatientRepository(self.connection)
        self.audit_logs = AuditRepository(self.connection)

    def close(self) -> None:
        if self._owns_connection:
            self.connection.close()

    def register_patient(
        self,
        *,
        full_name: str,
        username: str,
        password: str,
        date_of_birth: Optional[str] = None,
        optional_profile_fields: Optional[dict[str, Any]] = None,
    ) -> tuple[Patient, User]:
        full_name = validate_full_name(full_name)
        profile_json = self._serialize_profile(optional_profile_fields)

        user = self.auth_service.insert_user_without_commit(
            username, password, ROLE_PATIENT
        )
        patient = self.patients.insert(
            user_id=user.user_id,
            full_name=full_name,
            date_of_birth=date_of_birth,
            optional_profile_fields=profile_json,
        )
        self.audit_logs.record(
            "register_patient",
            user_id=user.user_id,
            entity_type="patient",
            entity_id=patient.patient_id,
        )
        self.connection.commit()

        user.patient_id = patient.patient_id
        return patient, user

    def get_patient(self, patient_id: int) -> Optional[Patient]:
        return self.patients.find_by_id(patient_id)

    def _serialize_profile(
        self, optional_profile_fields: Optional[dict[str, Any]]
    ) -> Optional[str]:
        if not optional_profile_fields:
            return None
        return json.dumps(optional_profile_fields)
