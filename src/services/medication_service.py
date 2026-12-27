"""Patient medication recording, listing, updates, and ingredient mapping."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from typing import Optional

from src.data.models import IngredientIdentity
from src.data.rxnorm_client import RxNormClient
from src.database.audit_repository import AuditRepository
from src.database.medication_repository import MedicationRepository
from src.exceptions import (
    ExternalSourceError,
    MedicationNotFoundError,
    PatientNotFoundError,
)
from src.models.patient_medication import STATUS_ACTIVE, PatientMedication
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService
from src.utils.validators import (
    validate_dose_unit,
    validate_dose_value,
    validate_frequency,
    validate_required_iso_date,
    validate_medication_dates,
    validate_patient_id,
    validate_prescriber,
    validate_product_name,
    validate_record_id,
    validate_route,
)


@dataclass(frozen=True)
class MedicationDetails:
    product_name: str
    dose_value: float
    dose_unit: str
    frequency: str
    route: str
    start_date: str
    end_date: Optional[str]
    prescriber: str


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
        self.rxnorm = rxnorm or RxNormClient()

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
        self._require_patient(validated_patient_id)
        self._authorize_write(validated_patient_id)

        details = self._validated_details(
            product_name=product_name,
            dose_value=dose_value,
            dose_unit=dose_unit,
            frequency=frequency,
            route=route,
            start_date=start_date,
            end_date=end_date,
            prescriber=prescriber,
        )
        mapping = self.resolve_product_to_ingredient(details.product_name)
        catalog = self.medications.insert_catalog_medication(
            product_name=details.product_name,
            generic_name=mapping.name if mapping.rxcui or mapping.name else None,
            ingredient_id=self._store_ingredient(mapping),
            rxcui=mapping.rxcui,
            strength=strength,
            dosage_form=dosage_form,
            route=details.route,
        )
        record_id = self.medications.insert_patient_medication(
            patient_id=validated_patient_id,
            medication_id=catalog.medication_id,
            dose_value=details.dose_value,
            dose_unit=details.dose_unit,
            frequency=details.frequency,
            start_date=details.start_date,
            end_date=details.end_date,
            prescriber=details.prescriber,
            status=STATUS_ACTIVE,
        )
        self._record_change("add_medication", record_id)
        self.connection.commit()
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
        record = self._require_record(patient_medication_id)
        self._authorize_write(record.patient_id)

        details = self._validated_details(
            product_name=product_name or record.product_name,
            dose_value=record.dose_value if dose_value is None else dose_value,
            dose_unit=dose_unit or record.dose_unit,
            frequency=frequency or record.frequency,
            route=route or record.route,
            start_date=start_date or record.start_date,
            end_date=record.end_date if end_date is None else end_date,
            prescriber=prescriber or record.prescriber or "",
        )
        mapping = self.resolve_product_to_ingredient(details.product_name)
        record.product_name = details.product_name
        record.dose_value = details.dose_value
        record.dose_unit = details.dose_unit
        record.frequency = details.frequency
        record.route = details.route
        record.start_date = details.start_date
        record.end_date = details.end_date
        record.prescriber = details.prescriber
        record.strength = strength if strength is not None else record.strength
        record.dosage_form = dosage_form if dosage_form is not None else record.dosage_form
        record.generic_name = mapping.name
        record.rxcui = mapping.rxcui
        record.ingredient_id = self._store_ingredient(mapping)
        record.ingredient_name = mapping.name if record.ingredient_id else None

        self.medications.update_patient_medication(record)
        self._record_change("update_medication", record.patient_medication_id)
        self.connection.commit()
        return self._require_record(record.patient_medication_id)

    def discontinue_medication(
        self,
        patient_medication_id: int | str,
        end_date: Optional[str] = None,
    ) -> PatientMedication:
        self.auth_service.enforce_role_access("manage_medications")
        record = self._require_record(patient_medication_id)
        discontinued_on = validate_required_iso_date(
            end_date or date.today().isoformat(),
            "End date",
        )
        validate_medication_dates(record.start_date, discontinued_on)
        self.medications.discontinue(record.patient_medication_id, discontinued_on)
        self._record_change("discontinue_medication", record.patient_medication_id)
        self.connection.commit()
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

    def resolve_product_to_ingredient(self, product_name: str) -> IngredientIdentity:
        cleaned = validate_product_name(product_name)
        catalog = self.medications.find_catalog_by_product_name(cleaned)
        if catalog and catalog.ingredient_id:
            ingredient = self.medications.find_ingredient_by_id(catalog.ingredient_id)
            if ingredient:
                return IngredientIdentity(
                    name=ingredient.name,
                    rxcui=ingredient.rxcui,
                )

        local = self.medications.find_ingredient_by_name(cleaned)
        if local:
            return IngredientIdentity(name=local.name, rxcui=local.rxcui)

        try:
            return self.rxnorm.resolve_ingredient(cleaned)
        except ExternalSourceError:
            return IngredientIdentity(name=cleaned, rxcui=None)

    def _authorized_patient_id(self, patient_id: int | str) -> int:
        validated_patient_id = validate_patient_id(patient_id)
        self._require_patient(validated_patient_id)
        self._authorize_read(validated_patient_id)
        return validated_patient_id

    def _validated_details(
        self,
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

    def _store_ingredient(self, mapping: IngredientIdentity) -> Optional[int]:
        if not mapping.rxcui:
            return None
        return self.medications.insert_ingredient(mapping.name, mapping.rxcui)

    def _require_patient(self, patient_id: int) -> None:
        if self.patient_service.get_patient(patient_id) is None:
            raise PatientNotFoundError(f"No patient found for ID {patient_id}.")

    def _require_record(self, patient_medication_id: int | str) -> PatientMedication:
        record_id = validate_record_id(patient_medication_id, "Medication record ID")
        record = self.medications.find_patient_medication(record_id)
        if record is None:
            raise MedicationNotFoundError(
                f"No medication record found for ID {record_id}."
            )
        return record

    def _authorize_read(self, patient_id: int) -> None:
        user = self.auth_service.session.require_authenticated()
        if user.is_doctor:
            self.auth_service.enforce_role_access("view_patients")
            return
        self.auth_service.enforce_role_access("view_own_medications")
        if user.patient_id != patient_id:
            raise PermissionError("Patients can view only their own medications.")

    def _authorize_write(self, patient_id: int) -> None:
        user = self.auth_service.session.require_authenticated()
        if user.is_doctor:
            self.auth_service.enforce_role_access("manage_medications")
            return
        self.auth_service.enforce_role_access("manage_own_medications")
        if user.patient_id != patient_id:
            raise PermissionError("Patients can change only their own medications.")

    def _record_change(self, action: str, record_id: int) -> None:
        user = self.auth_service.session.current_user
        self.audit_logs.record(
            action,
            user_id=user.user_id if user else None,
            entity_type="patient_medication",
            entity_id=record_id,
        )
