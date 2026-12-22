"""Authentication, session handling, and role checks."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.database.audit_repository import AuditRepository
from src.database.db_connection import get_connection
from src.database.user_repository import StoredUser, UserRepository
from src.exceptions import AuthenticationError, ValidationError
from src.models.session import Session
from src.models.user import ROLE_DOCTOR, VALID_ROLES, User
from src.utils.security import hash_password, verify_password
from src.utils.validators import validate_password, validate_username

DEFAULT_DOCTOR_USERNAME = "doctor"
DEFAULT_DOCTOR_PASSWORD = "doctor123"

__all__ = [
    "AuthService",
    "AuthenticationError",
    "DEFAULT_DOCTOR_PASSWORD",
    "DEFAULT_DOCTOR_USERNAME",
]


class AuthService:
    def __init__(self, connection: Optional[sqlite3.Connection] = None):
        self._owns_connection = connection is None
        self.connection = connection or get_connection()
        self.users = UserRepository(self.connection)
        self.audit_logs = AuditRepository(self.connection)
        self.session = Session()

    def close(self) -> None:
        if self._owns_connection:
            self.connection.close()

    def create_user(self, username: str, password: str, role: str) -> User:
        user = self._insert_user(username, password, role)
        self.connection.commit()
        return user

    def ensure_default_doctor(
        self,
        username: str = DEFAULT_DOCTOR_USERNAME,
        password: str = DEFAULT_DOCTOR_PASSWORD,
    ) -> User:
        stored = self.users.find_by_username(username)
        if stored is not None:
            return stored.user

        user = self.create_user(username, password, ROLE_DOCTOR)
        self._record_action(
            "create_default_doctor",
            user_id=user.user_id,
            entity_type="user",
            entity_id=user.user_id,
        )
        return user

    def authenticate(self, username: str, password: str) -> User:
        self._require_credentials(username, password)
        validated_username = self._validated_username(username)
        stored = self._matching_user(validated_username, password)
        self.session.start(stored.user)
        self._record_action(
            "login_success",
            user_id=stored.user.user_id,
            entity_type="user",
            entity_id=stored.user.user_id,
        )
        return stored.user

    def authenticate_doctor(self, username: str, password: str) -> User:
        return self._authenticate_for_role(
            username,
            password,
            expected_role_check=lambda user: user.is_doctor,
            failure_action="doctor_login_rejected_wrong_role",
            failure_message="Doctor credentials are required.",
        )

    def authenticate_patient(self, username: str, password: str) -> User:
        return self._authenticate_for_role(
            username,
            password,
            expected_role_check=lambda user: user.is_patient,
            failure_action="patient_login_rejected_wrong_role",
            failure_message="Patient credentials are required.",
        )

    def _authenticate_for_role(
        self,
        username: str,
        password: str,
        *,
        expected_role_check,
        failure_action: str,
        failure_message: str,
    ) -> User:
        user = self.authenticate(username, password)
        if expected_role_check(user):
            return user

        self.session.clear()
        self._record_action(
            failure_action,
            user_id=user.user_id,
            entity_type="user",
            entity_id=user.user_id,
        )
        raise AuthenticationError(failure_message)

    def logout(self) -> None:
        user = self.session.current_user
        user_id = user.user_id if user else None
        self.session.clear()
        self._record_action(
            "logout",
            user_id=user_id,
            entity_type="user",
            entity_id=user_id,
        )

    def enforce_role_access(self, action: str) -> User:
        return self.session.require_permission(action)

    def permitted_actions(self) -> list[str]:
        return self.session.permitted_actions()

    def insert_user_without_commit(
        self, username: str, password: str, role: str
    ) -> User:
        return self._insert_user(username, password, role)

    def _insert_user(self, username: str, password: str, role: str) -> User:
        username = validate_username(username)
        password = validate_password(password)
        self._require_supported_role(role)
        self._require_available_username(username)
        return self.users.insert(username, hash_password(password), role)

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
        self._record_action("login_failed", entity_type="user")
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

    def _record_action(
        self,
        action: str,
        *,
        user_id: Optional[int] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
    ) -> None:
        self.audit_logs.record(
            action,
            user_id=user_id,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        self.connection.commit()
