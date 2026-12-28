"""Patient medication recording, listing, and updates."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Optional

from src.data.rxnorm_client import RxNormClient
from src.database.audit_repository import AuditRepository
from src.database.medication_repository import MedicationRepository
from src.exceptions import MedicationNotFoundError
from src.models.patient_medication import MedicationDetails, PatientMedication
from src.services.auth_service import AuthService
from src.services.ingredient_resolver import IngredientResolver
from src.services.patient_service import PatientService
from src.utils.validators import (
    validate_dose_unit,
    validate_dose_value,
    validate_frequency,
    validate_medication_dates,
    validate_patient_id,
    validate_prescriber,
    validate_product_name,
    validate_record_id,
    validate_route,
)


class MedicationService:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
        rxnorm: Optional[RxNormClient] = None,
    ):
        self.auth_service = auth_service
        self.patient_service = patient_service
        self.connection: sqlite3.Connection = auth_service.connection
        self.medications = MedicationRepository(self.connection)
        self.audit_logs = AuditRepository(self.connection)
        self.resolver = IngredientResolver(self.connection, rxnorm)

    def add_medication(
        self,
        *,
        patient_id: int | str,
        product_name: str,
        dose_value: float | str,
        dose_unit: str,
        frequency: str,
        route: str,
        start_date: str,
        prescriber: str,
        end_date: Optional[str] = None,
        strength: Optional[str] = None,
        dosage_form: Optional[str] = None,
    ) -> PatientMedication:
        validated_patient_id = validate_patient_id(patient_id)
        self._authorize_write(validated_patient_id)
        self.patient_service.require_patient(validated_patient_id)

        details = _validated_details(
            product_name=product_name,
            dose_value=dose_value,
            dose_unit=dose_unit,
            frequency=frequency,
            route=route,
            start_date=start_date,
            end_date=end_date,
            prescriber=prescriber,
        )
        mapping = self.resolver.resolve(details.product_name)
        with self.connection:
            entry = self.medications.insert_medication_entry(
                product_name=details.product_name,
                generic_name=mapping.name,
                ingredient_id=self.resolver.store(mapping),
                rxcui=mapping.rxcui,
                strength=strength,
                dosage_form=dosage_form,
                route=details.route,
            )
            record_id = self.medications.insert_patient_medication(
                validated_patient_id, entry.medication_id, details
            )
            self._record_change("add_medication", record_id)
        return self._require_record(record_id)

    def update_medication(
        self,
        patient_medication_id: int | str,
        *,
        product_name: Optional[str] = None,
        dose_value: Optional[float | str] = None,
        dose_unit: Optional[str] = None,
        frequency: Optional[str] = None,
        route: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        prescriber: Optional[str] = None,
        strength: Optional[str] = None,
        dosage_form: Optional[str] = None,
    ) -> PatientMedication:
        self.auth_service.session.require_authenticated()
        record = self._require_record(patient_medication_id)
        self._authorize_write(record.patient_id)

        details = _merged_details(
            record,
            product_name=product_name,
            dose_value=dose_value,
            dose_unit=dose_unit,
            frequency=frequency,
            route=route,
            start_date=start_date,
            end_date=end_date,
            prescriber=prescriber,
        )
        mapping = self.resolver.resolve(details.product_name)
        with self.connection:
            record.apply_details(details, strength, dosage_form)
            record.apply_mapping(
                mapping.name, mapping.rxcui, self.resolver.store(mapping)
            )
            self.medications.update_patient_medication(record)
            self._record_change("update_medication", record.patient_medication_id)
        return self._require_record(record.patient_medication_id)

    def discontinue_medication(
        self,
        patient_medication_id: int | str,
        end_date: Optional[str] = None,
    ) -> PatientMedication:
        self.auth_service.enforce_role_access("manage_medications")
        record = self._require_record(patient_medication_id)
        _start, discontinued_on = validate_medication_dates(
            record.start_date, (end_date or "").strip() or date.today().isoformat()
        )
        with self.connection:
            self.medications.discontinue(record.patient_medication_id, discontinued_on)
            self._record_change("discontinue_medication", record.patient_medication_id)
        return self._require_record(record.patient_medication_id)

    def list_active_medications(self, patient_id: int | str) -> list[PatientMedication]:
        validated_patient_id = self._authorized_patient_id(patient_id)
        return self.medications.list_active_for_patient(validated_patient_id)

    def list_discontinued_medications(
        self, patient_id: int | str
    ) -> list[PatientMedication]:
        validated_patient_id = self._authorized_patient_id(patient_id)
        return self.medications.list_discontinued_for_patient(validated_patient_id)

    def list_medication_history(self, patient_id: int | str) -> list[PatientMedication]:
        validated_patient_id = self._authorized_patient_id(patient_id)
        return self.medications.list_history_for_patient(validated_patient_id)

    def _authorized_patient_id(self, patient_id: int | str) -> int:
        validated_patient_id = validate_patient_id(patient_id)
        self._authorize(
            validated_patient_id,
            doctor_action="view_patients",
            own_action="view_own_medications",
        )
        self.patient_service.require_patient(validated_patient_id)
        return validated_patient_id

    def _require_record(self, patient_medication_id: int | str) -> PatientMedication:
        record_id = validate_record_id(patient_medication_id, "Medication record ID")
        record = self.medications.find_patient_medication(record_id)
        if record is None:
            raise MedicationNotFoundError(
                f"No medication record found for ID {record_id}."
            )
        return record

    def _authorize_write(self, patient_id: int) -> None:
        self._authorize(
            patient_id,
            doctor_action="manage_medications",
            own_action="manage_own_medications",
        )

    def _authorize(
        self, patient_id: int, *, doctor_action: str, own_action: str
    ) -> None:
        self.auth_service.authorize_patient_access(
            patient_id,
            doctor_action=doctor_action,
            own_action=own_action,
            denied_message="Patients can access only their own medications.",
        )

    def _record_change(self, action: str, record_id: int) -> None:
        user = self.auth_service.session.require_authenticated()
        self.audit_logs.record(
            action,
            user_id=user.user_id,
            entity_type="patient_medication",
            entity_id=record_id,
        )


def _merged_details(record: PatientMedication, **changes) -> MedicationDetails:
    merged = {
        field: getattr(record, field) if value is None else value
        for field, value in changes.items()
    }
    return _validated_details(**merged)


def _validated_details(
    *,
    product_name: str,
    dose_value: float | str,
    dose_unit: str,
    frequency: str,
    route: str,
    start_date: str,
    end_date: Optional[str],
    prescriber: str,
) -> MedicationDetails:
    validated_start, validated_end = validate_medication_dates(start_date, end_date)
    return MedicationDetails(
        product_name=validate_product_name(product_name),
        dose_value=validate_dose_value(dose_value),
        dose_unit=validate_dose_unit(dose_unit),
        frequency=validate_frequency(frequency),
        route=validate_route(route),
        start_date=validated_start,
        end_date=validated_end,
        prescriber=validate_prescriber(prescriber),
    )
