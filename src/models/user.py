from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


ROLE_PATIENT = "patient"
ROLE_DOCTOR = "doctor"
VALID_ROLES = frozenset({ROLE_PATIENT, ROLE_DOCTOR})


@dataclass
class User:
    user_id: int
    username: str
    role: str
    is_active: bool = True
    patient_id: Optional[int] = None

    @property
    def is_doctor(self) -> bool:
        return self.role == ROLE_DOCTOR

    @property
    def is_patient(self) -> bool:
        return self.role == ROLE_PATIENT
