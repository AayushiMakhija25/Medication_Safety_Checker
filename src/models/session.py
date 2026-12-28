"""Authenticated session, selected patient, and role permissions."""

from __future__ import annotations

from typing import Optional

from src.models.user import ROLE_DOCTOR, ROLE_PATIENT, User

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    ROLE_PATIENT: frozenset(
        {
            "view_own_profile",
            "update_own_profile",
            "select_own_profile",
            "view_own_medications",
            "manage_own_medications",
            "request_safety_check",
            "view_own_reports",
        }
    ),
    ROLE_DOCTOR: frozenset(
        {
            "view_dashboard",
            "view_patients",
            "search_patient",
            "update_patient",
            "select_patient",
            "manage_medications",
            "run_safety_check",
            "view_alerts",
            "review_alerts",
            "view_audit_history",
            "import_reference_data",
            "review_mappings",
            "activate_rules",
        }
    ),
}


class Session:
    def __init__(self):
        self._current_user: Optional[User] = None
        self._selected_patient_id: Optional[int] = None

    @property
    def current_user(self) -> Optional[User]:
        return self._current_user

    @property
    def selected_patient_id(self) -> Optional[int]:
        return self._selected_patient_id

    @property
    def is_authenticated(self) -> bool:
        return self.current_user is not None

    def start(self, user: User) -> None:
        self._current_user = user
        self._selected_patient_id = user.patient_id if user.is_patient else None

    def clear(self) -> None:
        self._current_user = None
        self._selected_patient_id = None

    def select_patient(self, patient_id: int) -> None:
        self.require_authenticated()
        self._selected_patient_id = patient_id

    def require_authenticated(self) -> User:
        if self.current_user is None:
            raise PermissionError("No authenticated session.")
        return self.current_user

    def has_permission(self, action: str) -> bool:
        user = self.current_user
        if user is None:
            return False
        return action in ROLE_PERMISSIONS.get(user.role, frozenset())

    def require_permission(self, action: str) -> User:
        user = self.require_authenticated()
        if self.has_permission(action):
            return user
        raise PermissionError(
            f"Action '{action}' is not permitted for role '{user.role}'."
        )

    def permitted_actions(self) -> list[str]:
        user = self.current_user
        if user is None:
            return []
        return sorted(ROLE_PERMISSIONS.get(user.role, frozenset()))
