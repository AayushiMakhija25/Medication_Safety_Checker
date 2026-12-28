"""Patient registration, lookup, profile updates, and screening selection."""

from __future__ import annotations

from typing import Any, Optional

from src.database.audit_repository import AuditRepository
from src.database.patient_repository import PatientRepository
from src.exceptions import DuplicatePatientError, PatientNotFoundError
from src.models.patient import Patient, ValidatedProfile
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


class PatientService:
    def __init__(self, auth_service: AuthService):
        self.auth_service = auth_service
        self.connection = auth_service.connection
        self.patients = PatientRepository(self.connection)
        self.audit_logs = AuditRepository(self.connection)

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
        profile = _validated_profile(
            full_name=full_name,
            date_of_birth=date_of_birth,
            age=age,
            sex=sex,
        )
        requested_id = _optional_patient_id(patient_id)
        self._reject_duplicate_patient_id(requested_id)

        with self.connection:
            user = self.auth_service.insert_user_without_commit(
                username, password, ROLE_PATIENT
            )
            patient = self.patients.insert(
                patient_id=requested_id,
                user_id=user.user_id,
                profile=profile,
                optional_profile_fields=optional_profile_fields or None,
            )
            self._record_change("register_patient", user.user_id, patient.patient_id)

        user.patient_id = patient.patient_id
        return patient, user

    def find_patient(self, patient_id: int | str) -> Optional[Patient]:
        return self.patients.find_by_id(validate_patient_id(patient_id))

    def require_patient(self, patient_id: int | str) -> Patient:
        validated_id = validate_patient_id(patient_id)
        patient = self.find_patient(validated_id)
        if patient is None:
            raise PatientNotFoundError(f"No patient found for ID {validated_id}.")
        return patient

    def view_own_profile(self) -> Patient:
        return self.require_patient(self.own_patient_id())

    def own_patient_id(self) -> int:
        user = self.auth_service.enforce_role_access("view_own_profile")
        if user.patient_id is None:
            raise PatientNotFoundError("No patient profile is linked to this account.")
        return user.patient_id

    def search_patient(self, patient_id: int | str) -> Patient:
        self.auth_service.enforce_role_access("search_patient")
        return self.require_patient(patient_id)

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
        actor = self._authorize_profile_access(
            patient_id, doctor_action="update_patient", own_action="update_own_profile"
        )
        patient = self.require_patient(patient_id)
        profile = _merged_profile(
            patient,
            full_name=full_name,
            date_of_birth=date_of_birth,
            age=age,
            sex=sex,
        )
        patient.apply_profile(profile, optional_profile_fields)

        with self.connection:
            saved = self.patients.update(patient)
            self._record_change("update_patient", actor.user_id, saved.patient_id)
        return saved

    def select_patient_for_screening(self, patient_id: int | str) -> Patient:
        actor = self._authorize_profile_access(
            patient_id, doctor_action="select_patient", own_action="select_own_profile"
        )
        patient = self.require_patient(patient_id)

        with self.connection:
            self._record_change("select_patient", actor.user_id, patient.patient_id)
        self.auth_service.session.select_patient(patient.patient_id)
        return patient

    def select_own_profile(self) -> Patient:
        return self.select_patient_for_screening(self.own_patient_id())

    def selected_patient(self) -> Optional[Patient]:
        selected_id = self.auth_service.session.selected_patient_id
        if selected_id is None:
            return None
        return self.patients.find_by_id(selected_id)

    def _reject_duplicate_patient_id(self, patient_id: Optional[int]) -> None:
        if patient_id is None:
            return
        if self.patients.find_by_id(patient_id) is None:
            return
        raise DuplicatePatientError(
            f"Patient ID {patient_id} is already assigned to a profile."
        )

    def _authorize_profile_access(
        self, patient_id: int | str, *, doctor_action: str, own_action: str
    ) -> User:
        return self.auth_service.authorize_patient_access(
            validate_patient_id(patient_id),
            doctor_action=doctor_action,
            own_action=own_action,
            denied_message="Patients can access only their own profile.",
        )

    def _record_change(
        self, action: str, user_id: Optional[int], patient_id: int
    ) -> None:
        self.audit_logs.record(
            action,
            user_id=user_id,
            entity_type="patient",
            entity_id=patient_id,
        )


def _merged_profile(
    patient: Patient,
    *,
    full_name: Optional[str],
    date_of_birth: Optional[str],
    age: Optional[int | str],
    sex: Optional[str],
) -> ValidatedProfile:
    if age is None and not date_of_birth:
        age = patient.age
    return _validated_profile(
        full_name=_or_current(full_name, patient.full_name),
        date_of_birth=_or_current(date_of_birth, patient.date_of_birth),
        age=age,
        sex=_or_current(sex, patient.sex),
    )


def _or_current(value, current):
    return current if value is None else value


def _validated_profile(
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


def _optional_patient_id(patient_id: Optional[int | str]) -> Optional[int]:
    if patient_id is None or str(patient_id).strip() == "":
        return None
    return validate_patient_id(patient_id)
