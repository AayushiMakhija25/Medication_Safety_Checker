"""Module 1 — authentication, doctor session, and role checks."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.database.db_connection import get_connection
from src.models.session import Session
from src.models.user import ROLE_DOCTOR, ROLE_PATIENT, User
from src.utils.security import hash_password, verify_password
from src.utils.validators import validate_password, validate_username


class AuthenticationError(Exception):
    """Raised when login credentials are missing or invalid."""


class AuthService:
    def __init__(self, connection: Optional[sqlite3.Connection] = None):
        self._owns_connection = connection is None
        self.connection = connection or get_connection()
        self.session = Session()

    def close(self) -> None:
        if self._owns_connection:
            self.connection.close()

    def _log_audit(
        self,
        action: str,
        *,
        user_id: Optional[int] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO audit_logs (user_id, action, entity_type, entity_id)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, action, entity_type, entity_id),
        )
        self.connection.commit()

    def _fetch_user(self, username: str) -> Optional[tuple]:
        return self.connection.execute(
            """
            SELECT u.user_id, u.username, u.password_hash, u.role, u.is_active, p.patient_id
            FROM users u
            LEFT JOIN patients p ON p.user_id = u.user_id
            WHERE lower(u.username) = lower(?)
            """,
            (username,),
        ).fetchone()

    def _row_to_user(self, row: tuple) -> User:
        return User(
            user_id=row[0],
            username=row[1],
            role=row[3],
            is_active=bool(row[4]),
            patient_id=row[5],
        )

    def create_user(
        self,
        username: str,
        password: str,
        role: str,
        *,
        commit: bool = True,
    ) -> User:
        username = validate_username(username)
        password = validate_password(password)
        if role not in {ROLE_DOCTOR, ROLE_PATIENT}:
            raise ValueError(f"Unsupported role: {role}")

        existing = self._fetch_user(username)
        if existing:
            raise ValueError(f"Username '{username}' is already taken.")

        password_hash = hash_password(password)
        cursor = self.connection.execute(
            """
            INSERT INTO users (username, password_hash, role, is_active)
            VALUES (?, ?, ?, 1)
            """,
            (username, password_hash, role),
        )
        if commit:
            self.connection.commit()

        return User(
            user_id=cursor.lastrowid,
            username=username,
            role=role,
            is_active=True,
        )

    def ensure_default_doctor(
        self,
        username: str = "doctor",
        password: str = "doctor123",
    ) -> User:
        row = self._fetch_user(username)
        if row:
            return self._row_to_user(row)
        user = self.create_user(username, password, ROLE_DOCTOR)
        self._log_audit(
            "create_default_doctor",
            user_id=user.user_id,
            entity_type="user",
            entity_id=user.user_id,
        )
        return user

    def authenticate(self, username: str, password: str) -> User:
        """UC02 / UC03 — validate credentials; reject missing/incorrect login."""
        if not (username or "").strip() or password is None or password == "":
            self.session.clear()
            raise AuthenticationError("Username and password are required.")

        try:
            username = validate_username(username)
        except ValueError as exc:
            self.session.clear()
            raise AuthenticationError(str(exc)) from exc

        row = self._fetch_user(username)
        if row is None or not bool(row[4]) or not verify_password(password, row[2]):
            self.session.clear()
            self._log_audit(
                "login_failed",
                entity_type="user",
            )
            raise AuthenticationError("Invalid username or password.")

        user = self._row_to_user(row)
        self.session.start(user)
        self._log_audit(
            "login_success",
            user_id=user.user_id,
            entity_type="user",
            entity_id=user.user_id,
        )
        return user

    def authenticate_doctor(self, username: str, password: str) -> User:
        """UC02 — doctor-only authentication for the doctor dashboard."""
        user = self.authenticate(username, password)
        if user.role != ROLE_DOCTOR:
            self.session.clear()
            self._log_audit(
                "doctor_login_rejected_wrong_role",
                user_id=user.user_id,
                entity_type="user",
                entity_id=user.user_id,
            )
            raise AuthenticationError("Doctor credentials are required.")
        return user

    def logout(self) -> None:
        """UC05 — end doctor (or any) session and clear auth state."""
        user = self.session.current_user
        user_id = user.user_id if user else None
        self.session.clear()
        self._log_audit(
            "logout",
            user_id=user_id,
            entity_type="user",
            entity_id=user_id,
        )

    def enforce_role_access(self, action: str) -> User:
        """UC04 — allow only actions permitted for the current role."""
        return self.session.require_permission(action)

    def permitted_actions(self) -> list[str]:
        return self.session.permitted_actions()
