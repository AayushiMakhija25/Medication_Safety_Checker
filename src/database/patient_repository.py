"""Persistence for patient profiles."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

from src.exceptions import PatientNotFoundError
from src.models.patient import Patient, ValidatedProfile


class PatientRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def insert(
        self,
        *,
        user_id: int,
        profile: ValidatedProfile,
        optional_profile_fields: Optional[dict[str, Any]],
        patient_id: Optional[int] = None,
    ) -> Patient:
        cursor = self.connection.execute(
            """
            INSERT INTO patients (
                patient_id, user_id, full_name, date_of_birth, age, sex,
                optional_profile_fields
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                user_id,
                profile.full_name,
                profile.date_of_birth,
                profile.age,
                profile.sex,
                _encode_fields(optional_profile_fields),
            ),
        )
        return self._require(cursor.lastrowid)

    def find_by_id(self, patient_id: int) -> Optional[Patient]:
        row = self.connection.execute(
            """
            SELECT patient_id, user_id, full_name, date_of_birth, age, sex,
                   optional_profile_fields, created_at
            FROM patients
            WHERE patient_id = ?
            """,
            (patient_id,),
        ).fetchone()
        return _row_to_patient(row)

    def update(self, patient: Patient) -> Patient:
        self.connection.execute(
            """
            UPDATE patients
            SET full_name = ?, date_of_birth = ?, age = ?, sex = ?,
                optional_profile_fields = ?
            WHERE patient_id = ?
            """,
            (
                patient.full_name,
                patient.date_of_birth,
                patient.age,
                patient.sex,
                _encode_fields(patient.optional_profile_fields),
                patient.patient_id,
            ),
        )
        return self._require(patient.patient_id)

    def _require(self, patient_id: int) -> Patient:
        patient = self.find_by_id(patient_id)
        if patient is None:
            raise PatientNotFoundError(f"Patient {patient_id} was not saved.")
        return patient


def _row_to_patient(row: sqlite3.Row | None) -> Optional[Patient]:
    if row is None:
        return None
    return Patient(
        patient_id=row["patient_id"],
        user_id=row["user_id"],
        full_name=row["full_name"],
        date_of_birth=row["date_of_birth"],
        age=row["age"],
        sex=row["sex"],
        optional_profile_fields=_decode_fields(row["optional_profile_fields"]),
        created_at=row["created_at"],
    )


def _encode_fields(fields: Optional[dict[str, Any]]) -> Optional[str]:
    return json.dumps(fields) if fields else None


def _decode_fields(stored: Optional[str]) -> Optional[dict[str, Any]]:
    return json.loads(stored) if stored else None
