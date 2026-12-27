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
        age: Optional[int],
        sex: Optional[str],
        optional_profile_fields: Optional[str],
    ) -> Patient:
        cursor = self.connection.execute(
            """
            INSERT INTO patients (
                user_id, full_name, date_of_birth, age, sex,
                optional_profile_fields
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                full_name,
                date_of_birth,
                age,
                sex,
                optional_profile_fields,
            ),
        )
        return Patient(
            patient_id=cursor.lastrowid,
            user_id=user_id,
            full_name=full_name,
            date_of_birth=date_of_birth,
            age=age,
            sex=sex,
            optional_profile_fields=optional_profile_fields,
        )

    def insert_with_id(
        self,
        *,
        patient_id: int,
        user_id: int,
        full_name: str,
        date_of_birth: Optional[str],
        age: Optional[int],
        sex: Optional[str],
        optional_profile_fields: Optional[str],
    ) -> Patient:
        self.connection.execute(
            """
            INSERT INTO patients (
                patient_id, user_id, full_name, date_of_birth, age, sex,
                optional_profile_fields
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                user_id,
                full_name,
                date_of_birth,
                age,
                sex,
                optional_profile_fields,
            ),
        )
        return Patient(
            patient_id=patient_id,
            user_id=user_id,
            full_name=full_name,
            date_of_birth=date_of_birth,
            age=age,
            sex=sex,
            optional_profile_fields=optional_profile_fields,
        )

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

    def find_by_user_id(self, user_id: int) -> Optional[Patient]:
        row = self.connection.execute(
            """
            SELECT patient_id, user_id, full_name, date_of_birth, age, sex,
                   optional_profile_fields, created_at
            FROM patients
            WHERE user_id = ?
            """,
            (user_id,),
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
                patient.optional_profile_fields,
                patient.patient_id,
            ),
        )
        updated = self.find_by_id(patient.patient_id)
        if updated is None:
            raise RuntimeError(f"Patient {patient.patient_id} was not updated.")
        return updated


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
        optional_profile_fields=row["optional_profile_fields"],
        created_at=row["created_at"],
    )
