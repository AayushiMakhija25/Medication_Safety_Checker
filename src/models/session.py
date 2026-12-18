"""In-memory authenticated session for CLI / app runtime."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Set

from src.models.user import ROLE_DOCTOR, ROLE_PATIENT, User

ROLE_PERMISSIONS: dict[str, Set[str]] = {
    ROLE_PATIENT: {
        "view_own_profile",
        "view_own_medications",
        "request_safety_check",
    },
    ROLE_DOCTOR: {
        "view_dashboard",
        "view_patients",
        "manage_medications",
        "run_safety_check",
        "view_alerts",
        "end_session",
    },
}


@dataclass
class Session:
    current_user: Optional[User] = None
    _authenticated: bool = field(default=False, init=False)

    @property
    def is_authenticated(self) -> bool:
        return self._authenticated and self.current_user is not None

    def start(self, user: User) -> None:
        self.current_user = user
        self._authenticated = True

    def clear(self) -> None:
        self.current_user = None
        self._authenticated = False

    def require_authenticated(self) -> User:
        if not self.is_authenticated or self.current_user is None:
            raise PermissionError("No authenticated session.")
        return self.current_user

    def has_permission(self, action: str) -> bool:
        if not self.is_authenticated or self.current_user is None:
            return False
        return action in ROLE_PERMISSIONS.get(self.current_user.role, set())

    def require_permission(self, action: str) -> User:
        user = self.require_authenticated()
        if not self.has_permission(action):
            raise PermissionError(
                f"Action '{action}' is not permitted for role '{user.role}'."
            )
        return user

    def permitted_actions(self) -> list[str]:
        if not self.is_authenticated or self.current_user is None:
            return []
        return sorted(ROLE_PERMISSIONS.get(self.current_user.role, set()))
