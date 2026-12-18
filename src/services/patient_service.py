"""Patient registration and profile helpers (UC01)."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from src.database.db_connection import get_connection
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
        if auth_service is not None:
            self.auth_service = auth_service
            self.connection = auth_service.connection
        else:
            self.connection = connection or get_connection()
            self.auth_service = AuthService(self.connection)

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
        """
        UC01 — register patient access.

        Creates a patient-role user and patient profile, returning the unique
        Patient ID for future medication records.
        """
        full_name = validate_full_name(full_name)
        profile_json = (
            json.dumps(optional_profile_fields)
            if optional_profile_fields
            else None
        )

        user = self.auth_service.create_user(
            username,
            password,
            ROLE_PATIENT,
            commit=False,
        )

        cursor = self.connection.execute(
            """
            INSERT INTO patients (
                user_id, full_name, date_of_birth, optional_profile_fields
            ) VALUES (?, ?, ?, ?)
            """,
            (user.user_id, full_name, date_of_birth, profile_json),
        )
        patient_id = cursor.lastrowid
        self.connection.commit()

        self.connection.execute(
            """
            INSERT INTO audit_logs (user_id, action, entity_type, entity_id)
            VALUES (?, ?, ?, ?)
            """,
            (user.user_id, "register_patient", "patient", patient_id),
        )
        self.connection.commit()

        patient = Patient(
            patient_id=patient_id,
            user_id=user.user_id,
            full_name=full_name,
            date_of_birth=date_of_birth,
            optional_profile_fields=profile_json,
        )
        user.patient_id = patient_id
        return patient, user

    def get_patient(self, patient_id: int) -> Optional[Patient]:
        row = self.connection.execute(
            """
            SELECT patient_id, user_id, full_name, date_of_birth,
                   optional_profile_fields, created_at
            FROM patients
            WHERE patient_id = ?
            """,
            (patient_id,),
        ).fetchone()
        if not row:
            return None
        return Patient(
            patient_id=row[0],
            user_id=row[1],
            full_name=row[2],
            date_of_birth=row[3],
            optional_profile_fields=row[4],
            created_at=row[5],
        )
