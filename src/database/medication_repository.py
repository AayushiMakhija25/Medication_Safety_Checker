"""Persistence for catalog medications and patient medication records."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.ingredient import StoredIngredient
from src.models.medication import Medication
from src.models.patient_medication import (
    STATUS_ACTIVE,
    STATUS_DISCONTINUED,
    PatientMedication,
)


class MedicationRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def find_catalog_by_product_name(self, product_name: str) -> Optional[Medication]:
        row = self.connection.execute(
            """
            SELECT medication_id, product_name, generic_name, ingredient_id, rxcui,
                   strength, dosage_form, route
            FROM medications
            WHERE lower(product_name) = lower(?)
            ORDER BY ingredient_id IS NULL,
                     medication_id IN (SELECT medication_id FROM patient_medications),
                     medication_id
            """,
            (product_name,),
        ).fetchone()
        return _row_to_medication(row)

    def find_ingredient_by_id(self, ingredient_id: int) -> Optional[StoredIngredient]:
        row = self.connection.execute(
            """
            SELECT ingredient_id, name, rxcui
            FROM ingredients
            WHERE ingredient_id = ?
            """,
            (ingredient_id,),
        ).fetchone()
        return _row_to_ingredient(row)

    def find_ingredient_by_name(self, name: str) -> Optional[StoredIngredient]:
        row = self.connection.execute(
            """
            SELECT ingredient_id, name, rxcui
            FROM ingredients
            WHERE lower(name) = lower(?)
            """,
            (name,),
        ).fetchone()
        return _row_to_ingredient(row)

    def find_ingredient_by_rxcui(self, rxcui: str) -> Optional[StoredIngredient]:
        row = self.connection.execute(
            """
            SELECT ingredient_id, name, rxcui
            FROM ingredients
            WHERE rxcui = ?
            """,
            (rxcui,),
        ).fetchone()
        return _row_to_ingredient(row)

    def insert_ingredient(self, name: str, rxcui: Optional[str]) -> int:
        existing = self.find_ingredient_by_name(name)
        if existing:
            return existing.ingredient_id
        if rxcui:
            by_rxcui = self.find_ingredient_by_rxcui(rxcui)
            if by_rxcui:
                return by_rxcui.ingredient_id
        cursor = self.connection.execute(
            "INSERT INTO ingredients (name, rxcui) VALUES (?, ?)",
            (name, rxcui),
        )
        return cursor.lastrowid

    def insert_catalog_medication(
        self,
        *,
        product_name: str,
        generic_name: Optional[str],
        ingredient_id: Optional[int],
        rxcui: Optional[str],
        strength: Optional[str],
        dosage_form: Optional[str],
        route: Optional[str],
    ) -> Medication:
        cursor = self.connection.execute(
            """
            INSERT INTO medications (
                product_name, generic_name, ingredient_id, rxcui,
                strength, dosage_form, route
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_name,
                generic_name,
                ingredient_id,
                rxcui,
                strength,
                dosage_form,
                route,
            ),
        )
        return Medication(
            medication_id=cursor.lastrowid,
            product_name=product_name,
            generic_name=generic_name,
            ingredient_id=ingredient_id,
            rxcui=rxcui,
            strength=strength,
            dosage_form=dosage_form,
            route=route,
        )

    def insert_patient_medication(
        self,
        *,
        patient_id: int,
        medication_id: int,
        dose_value: float,
        dose_unit: str,
        frequency: str,
        start_date: str,
        end_date: Optional[str],
        prescriber: str,
        status: str,
    ) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO patient_medications (
                patient_id, medication_id, dose_value, dose_unit, frequency,
                start_date, end_date, prescriber, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                medication_id,
                dose_value,
                dose_unit,
                frequency,
                start_date,
                end_date,
                prescriber,
                status,
            ),
        )
        return cursor.lastrowid

    def find_patient_medication(
        self, patient_medication_id: int
    ) -> Optional[PatientMedication]:
        row = self.connection.execute(
            _PATIENT_MEDICATION_SELECT + " WHERE pm.patient_medication_id = ?",
            (patient_medication_id,),
        ).fetchone()
        return _row_to_patient_medication(row)

    def list_history_for_patient(self, patient_id: int) -> list[PatientMedication]:
        rows = self.connection.execute(
            _PATIENT_MEDICATION_SELECT
            + " WHERE pm.patient_id = ? ORDER BY pm.patient_medication_id",
            (patient_id,),
        ).fetchall()
        return [_row_to_patient_medication(row) for row in rows]

    def list_active_for_patient(self, patient_id: int) -> list[PatientMedication]:
        return self._list_for_patient_with_status(patient_id, STATUS_ACTIVE)

    def list_discontinued_for_patient(
        self, patient_id: int
    ) -> list[PatientMedication]:
        return self._list_for_patient_with_status(patient_id, STATUS_DISCONTINUED)

    def _list_for_patient_with_status(
        self, patient_id: int, status: str
    ) -> list[PatientMedication]:
        rows = self.connection.execute(
            _PATIENT_MEDICATION_SELECT
            + """
            WHERE pm.patient_id = ? AND pm.status = ?
            ORDER BY pm.patient_medication_id
            """,
            (patient_id, status),
        ).fetchall()
        return [_row_to_patient_medication(row) for row in rows]

    def update_patient_medication(self, record: PatientMedication) -> None:
        self._detach_shared_catalog_entry(record)
        self.connection.execute(
            """
            UPDATE patient_medications
            SET medication_id = ?, dose_value = ?, dose_unit = ?, frequency = ?,
                start_date = ?, end_date = ?, prescriber = ?, status = ?
            WHERE patient_medication_id = ?
            """,
            (
                record.medication_id,
                record.dose_value,
                record.dose_unit,
                record.frequency,
                record.start_date,
                record.end_date,
                record.prescriber,
                record.status,
                record.patient_medication_id,
            ),
        )
        self.connection.execute(
            """
            UPDATE medications
            SET product_name = ?, generic_name = ?, ingredient_id = ?, rxcui = ?,
                strength = ?, dosage_form = ?, route = ?
            WHERE medication_id = ?
            """,
            (
                record.product_name,
                record.generic_name,
                record.ingredient_id,
                record.rxcui,
                record.strength,
                record.dosage_form,
                record.route,
                record.medication_id,
            ),
        )

    def _detach_shared_catalog_entry(self, record: PatientMedication) -> None:
        users = self.connection.execute(
            "SELECT COUNT(*) FROM patient_medications WHERE medication_id = ?",
            (record.medication_id,),
        ).fetchone()[0]
        if users <= 1:
            return
        own_entry = self.insert_catalog_medication(
            product_name=record.product_name,
            generic_name=record.generic_name,
            ingredient_id=record.ingredient_id,
            rxcui=record.rxcui,
            strength=record.strength,
            dosage_form=record.dosage_form,
            route=record.route,
        )
        record.medication_id = own_entry.medication_id

    def discontinue(self, patient_medication_id: int, end_date: str) -> None:
        self.connection.execute(
            """
            UPDATE patient_medications
            SET status = ?, end_date = ?
            WHERE patient_medication_id = ?
            """,
            (STATUS_DISCONTINUED, end_date, patient_medication_id),
        )


_PATIENT_MEDICATION_SELECT = """
    SELECT pm.patient_medication_id, pm.patient_id, pm.medication_id, pm.dose_value,
           pm.dose_unit, pm.frequency, pm.start_date, pm.end_date, pm.prescriber,
           pm.status, m.product_name, m.generic_name, m.ingredient_id, m.rxcui,
           m.strength, m.dosage_form, m.route, i.name AS ingredient_name
    FROM patient_medications pm
    JOIN medications m ON m.medication_id = pm.medication_id
    LEFT JOIN ingredients i ON i.ingredient_id = m.ingredient_id
"""


def _row_to_ingredient(
    row: sqlite3.Row | None,
) -> Optional[StoredIngredient]:
    if row is None:
        return None
    return StoredIngredient(
        ingredient_id=row["ingredient_id"],
        name=row["name"],
        rxcui=row["rxcui"],
    )


def _row_to_medication(row: sqlite3.Row | None) -> Optional[Medication]:
    if row is None:
        return None
    return Medication(
        medication_id=row["medication_id"],
        product_name=row["product_name"],
        generic_name=row["generic_name"],
        ingredient_id=row["ingredient_id"],
        rxcui=row["rxcui"],
        strength=row["strength"],
        dosage_form=row["dosage_form"],
        route=row["route"],
    )


def _row_to_patient_medication(
    row: sqlite3.Row | None,
) -> Optional[PatientMedication]:
    if row is None:
        return None
    return PatientMedication(
        patient_medication_id=row["patient_medication_id"],
        patient_id=row["patient_id"],
        medication_id=row["medication_id"],
        product_name=row["product_name"],
        generic_name=row["generic_name"],
        ingredient_id=row["ingredient_id"],
        ingredient_name=row["ingredient_name"],
        rxcui=row["rxcui"],
        strength=row["strength"],
        dosage_form=row["dosage_form"],
        route=row["route"],
        dose_value=row["dose_value"],
        dose_unit=row["dose_unit"],
        frequency=row["frequency"],
        start_date=row["start_date"],
        end_date=row["end_date"],
        prescriber=row["prescriber"],
        status=row["status"],
    )
