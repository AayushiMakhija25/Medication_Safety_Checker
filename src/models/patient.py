from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Patient:
    patient_id: int
    full_name: str
    date_of_birth: Optional[str] = None
    age: Optional[int] = None
    sex: Optional[str] = None
    optional_profile_fields: Optional[str] = None
    user_id: Optional[int] = None
    created_at: Optional[str] = None
