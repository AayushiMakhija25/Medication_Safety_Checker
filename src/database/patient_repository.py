"""Persistence for patient profiles."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.patient import Patient


class PatientRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def insert(
        self,
        *,
        user_id: int,
        full_name: str,
        date_of_birth: Optional[str],
        optional_profile_fields: Optional[str],
    ) -> Patient:
        cursor = self.connection.execute(
            """
            INSERT INTO patients (
                user_id, full_name, date_of_birth, optional_profile_fields
            ) VALUES (?, ?, ?, ?)
            """,
            (user_id, full_name, date_of_birth, optional_profile_fields),
        )
        return Patient(
            patient_id=cursor.lastrowid,
            user_id=user_id,
            full_name=full_name,
            date_of_birth=date_of_birth,
            optional_profile_fields=optional_profile_fields,
        )

    def find_by_id(self, patient_id: int) -> Optional[Patient]:
        row = self.connection.execute(
            """
            SELECT patient_id, user_id, full_name, date_of_birth,
                   optional_profile_fields, created_at
            FROM patients
            WHERE patient_id = ?
            """,
            (patient_id,),
        ).fetchone()
        if row is None:
            return None
        return Patient(
            patient_id=row["patient_id"],
            user_id=row["user_id"],
            full_name=row["full_name"],
            date_of_birth=row["date_of_birth"],
            optional_profile_fields=row["optional_profile_fields"],
            created_at=row["created_at"],
        )
