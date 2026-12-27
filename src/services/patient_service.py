"""Patient registration, lookup, profile updates, and screening selection."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any, Optional

from src.database.audit_repository import AuditRepository
from src.database.patient_repository import PatientRepository
from src.exceptions import DuplicatePatientError, PatientNotFoundError, ValidationError
from src.models.patient import Patient
from src.models.user import ROLE_PATIENT, User
from src.services.auth_service import AuthService
from src.utils.validators import (
    age_from_date_of_birth,
    require_birth_details,
    validate_age,
    validate_date_of_birth,
    validate_full_name,
    validate_patient_id,
    validate_sex,
)


@dataclass(frozen=True)
class ValidatedProfile:
    full_name: str
    date_of_birth: Optional[str]
    age: Optional[int]
    sex: Optional[str]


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
        age: Optional[int | str] = None,
        sex: Optional[str] = None,
        optional_profile_fields: Optional[dict[str, Any]] = None,
        patient_id: Optional[int | str] = None,
    ) -> tuple[Patient, User]:
        profile = self._validated_profile(
            full_name=full_name,
            date_of_birth=date_of_birth,
            age=age,
            sex=sex,
        )
        requested_id = self._optional_patient_id(patient_id)
        self._reject_duplicate_patient_id(requested_id)

        user = self.auth_service.insert_user_without_commit(
            username, password, ROLE_PATIENT
        )
        serialized_fields = self._serialize_profile(optional_profile_fields)
        if requested_id is None:
            patient = self.patients.insert(
                user_id=user.user_id,
                full_name=profile.full_name,
                date_of_birth=profile.date_of_birth,
                age=profile.age,
                sex=profile.sex,
                optional_profile_fields=serialized_fields,
            )
        else:
            patient = self.patients.insert_with_id(
                patient_id=requested_id,
                user_id=user.user_id,
                full_name=profile.full_name,
                date_of_birth=profile.date_of_birth,
                age=profile.age,
                sex=profile.sex,
                optional_profile_fields=serialized_fields,
            )
        self._record_change("register_patient", user.user_id, patient.patient_id)
        self.connection.commit()

        user.patient_id = patient.patient_id
        return patient, user

    def get_patient(self, patient_id: int | str) -> Optional[Patient]:
        return self.patients.find_by_id(validate_patient_id(patient_id))

    def find_patient(self, patient_id: int | str) -> Patient:
        validated_id = validate_patient_id(patient_id)
        patient = self.patients.find_by_id(validated_id)
        if patient is None:
            raise PatientNotFoundError(f"No patient found for ID {validated_id}.")
        return patient

    def view_own_profile(self) -> Patient:
        user = self.auth_service.enforce_role_access("view_own_profile")
        if user.patient_id is None:
            raise PatientNotFoundError("No patient profile is linked to this account.")
        return self.find_patient(user.patient_id)

    def search_patient(self, patient_id: int | str) -> Patient:
        self.auth_service.enforce_role_access("search_patient")
        return self.find_patient(patient_id)

    def update_patient(
        self,
        patient_id: int | str,
        *,
        full_name: Optional[str] = None,
        date_of_birth: Optional[str] = None,
        age: Optional[int | str] = None,
        sex: Optional[str] = None,
        optional_profile_fields: Optional[dict[str, Any]] = None,
    ) -> Patient:
        patient = self.find_patient(patient_id)
        self._authorize_profile_update(patient)

        updated_profile = self._validated_profile(
            full_name=full_name if full_name is not None else patient.full_name,
            date_of_birth=(
                date_of_birth if date_of_birth is not None else patient.date_of_birth
            ),
            age=age if age is not None else patient.age,
            sex=sex if sex is not None else patient.sex,
        )
        patient.full_name = updated_profile.full_name
        patient.date_of_birth = updated_profile.date_of_birth
        patient.age = updated_profile.age
        patient.sex = updated_profile.sex
        if optional_profile_fields is not None:
            patient.optional_profile_fields = self._serialize_profile(
                optional_profile_fields
            )

        saved = self.patients.update(patient)
        actor = self.auth_service.session.current_user
        actor_id = actor.user_id if actor else None
        self._record_change("update_patient", actor_id, saved.patient_id)
        self.connection.commit()
        return saved

    def select_patient_for_screening(self, patient_id: int | str) -> Patient:
        patient = self.find_patient(patient_id)
        user = self.auth_service.session.require_authenticated()
        if user.is_patient:
            self.auth_service.enforce_role_access("select_own_profile")
            if user.patient_id != patient.patient_id:
                raise PermissionError("Patients can select only their own profile.")
        else:
            self.auth_service.enforce_role_access("select_patient")

        self.auth_service.session.select_patient(patient.patient_id)
        actor_id = user.user_id
        self._record_change("select_patient", actor_id, patient.patient_id)
        self.connection.commit()
        return patient

    def selected_patient(self) -> Optional[Patient]:
        selected_id = self.auth_service.session.selected_patient_id
        if selected_id is None:
            return None
        return self.patients.find_by_id(selected_id)

    def _validated_profile(
        self,
        *,
        full_name: str,
        date_of_birth: Optional[str],
        age: Optional[int | str],
        sex: Optional[str],
    ) -> ValidatedProfile:
        validated_name = validate_full_name(full_name)
        validated_dob = validate_date_of_birth(date_of_birth)
        validated_age = validate_age(age)
        validated_sex = validate_sex(sex)
        require_birth_details(validated_dob, validated_age)
        if validated_dob and validated_age is None:
            validated_age = age_from_date_of_birth(validated_dob)
        return ValidatedProfile(
            full_name=validated_name,
            date_of_birth=validated_dob,
            age=validated_age,
            sex=validated_sex,
        )

    def _optional_patient_id(self, patient_id: Optional[int | str]) -> Optional[int]:
        if patient_id is None or str(patient_id).strip() == "":
            return None
        return validate_patient_id(patient_id)

    def _reject_duplicate_patient_id(self, patient_id: Optional[int]) -> None:
        if patient_id is None:
            return
        if self.patients.find_by_id(patient_id) is None:
            return
        raise DuplicatePatientError(
            f"Patient ID {patient_id} is already assigned to a profile."
        )

    def _authorize_profile_update(self, patient: Patient) -> None:
        user = self.auth_service.session.require_authenticated()
        if user.is_doctor:
            self.auth_service.enforce_role_access("update_patient")
            return
        self.auth_service.enforce_role_access("update_own_profile")
        if user.patient_id != patient.patient_id:
            raise PermissionError("Patients can update only their own profile.")

    def _serialize_profile(
        self, optional_profile_fields: Optional[dict[str, Any]]
    ) -> Optional[str]:
        if not optional_profile_fields:
            return None
        return json.dumps(optional_profile_fields)

    def _record_change(
        self, action: str, user_id: Optional[int], patient_id: int
    ) -> None:
        self.audit_logs.record(
            action,
            user_id=user_id,
            entity_type="patient",
            entity_id=patient_id,
        )
