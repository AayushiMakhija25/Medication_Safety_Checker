"""Authentication, session handling, and role checks."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.database.audit_repository import AuditRepository
from src.database.user_repository import StoredUser, UserRepository
from src.exceptions import AuthenticationError, ValidationError
from src.models.session import Session
from src.models.user import ROLE_DOCTOR, ROLE_PATIENT, VALID_ROLES, User
from src.utils.security import hash_password, verify_password
from src.utils.validators import validate_password, validate_username

DEFAULT_DOCTOR_USERNAME = "doctor"
DEFAULT_DOCTOR_PASSWORD = "doctor123"


class AuthService:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        self.users = UserRepository(connection)
        self.audit_logs = AuditRepository(connection)
        self.session = Session()

    def ensure_default_doctor(
        self,
        username: str = DEFAULT_DOCTOR_USERNAME,
        password: str = DEFAULT_DOCTOR_PASSWORD,
    ) -> User:
        stored = self.users.find_by_username(username)
        if stored is not None:
            return stored.user

        with self.connection:
            user = self.insert_user_without_commit(username, password, ROLE_DOCTOR)
            self._record_action("create_default_doctor", user.user_id)
        return user

    def authenticate(self, username: str, password: str) -> User:
        return self._start_session(self._verified_user(username, password))

    def authenticate_doctor(self, username: str, password: str) -> User:
        return self._authenticate_for_role(username, password, ROLE_DOCTOR)

    def authenticate_patient(self, username: str, password: str) -> User:
        return self._authenticate_for_role(username, password, ROLE_PATIENT)

    def logout(self) -> None:
        user = self.session.current_user
        self.session.clear()
        self._record_action("logout", user.user_id if user else None)

    def enforce_role_access(self, action: str) -> User:
        return self.session.require_permission(action)

    def authorize_patient_access(
        self,
        patient_id: int,
        *,
        doctor_action: str,
        own_action: str,
        denied_message: str,
    ) -> User:
        user = self.session.require_authenticated()
        if user.is_doctor:
            return self.enforce_role_access(doctor_action)
        self.enforce_role_access(own_action)
        if user.patient_id != patient_id:
            raise PermissionError(denied_message)
        return user

    def insert_user_without_commit(
        self, username: str, password: str, role: str
    ) -> User:
        username = validate_username(username)
        password = validate_password(password)
        self._require_supported_role(role)
        self._require_available_username(username)
        return self.users.insert(username, hash_password(password), role)

    def _authenticate_for_role(
        self, username: str, password: str, expected_role: str
    ) -> User:
        user = self._verified_user(username, password)
        if user.role == expected_role:
            return self._start_session(user)

        self.session.clear()
        self._record_action(f"{expected_role}_login_rejected_wrong_role", user.user_id)
        raise AuthenticationError(f"{expected_role.capitalize()} credentials are required.")

    def _verified_user(self, username: str, password: str) -> User:
        self._require_credentials(username, password)
        validated_username = self._validated_username(username)
        return self._matching_user(validated_username, password).user

    def _start_session(self, user: User) -> User:
        self.session.start(user)
        self._record_action("login_success", user.user_id)
        return user

    def _require_credentials(self, username: str, password: str) -> None:
        if (username or "").strip() and password:
            return
        self.session.clear()
        raise AuthenticationError("Username and password are required.")

    def _validated_username(self, username: str) -> str:
        try:
            return validate_username(username)
        except ValidationError as error:
            self.session.clear()
            raise AuthenticationError(str(error)) from error

    def _matching_user(self, username: str, password: str) -> StoredUser:
        stored = self.users.find_by_username(username)
        if self._credentials_match(stored, password):
            return stored

        self.session.clear()
        self._record_action("login_failed")
        raise AuthenticationError("Invalid username or password.")

    def _credentials_match(
        self, stored: Optional[StoredUser], password: str
    ) -> bool:
        if stored is None or not stored.user.is_active:
            return False
        return verify_password(password, stored.password_hash)

    def _require_supported_role(self, role: str) -> None:
        if role in VALID_ROLES:
            return
        raise ValidationError(f"Unsupported role: {role}")

    def _require_available_username(self, username: str) -> None:
        if self.users.find_by_username(username) is None:
            return
        raise ValidationError(f"Username '{username}' is already taken.")

    def _record_action(self, action: str, user_id: Optional[int] = None) -> None:
        with self.connection:
            self.audit_logs.record(
                action,
                user_id=user_id,
                entity_type="user",
                entity_id=user_id,
            )
