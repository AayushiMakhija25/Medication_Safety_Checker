from __future__ import annotations

from dataclasses import dataclass

from src.models.user import ROLE_DOCTOR, User


@dataclass
class Doctor:
    user_id: int
    username: str
    is_active: bool = True

    @classmethod
    def from_user(cls, user: User) -> "Doctor":
        if user.role != ROLE_DOCTOR:
            raise ValueError("User is not a doctor.")
        return cls(
            user_id=user.user_id,
            username=user.username,
            is_active=user.is_active,
        )
