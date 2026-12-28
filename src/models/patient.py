from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class ValidatedProfile:
    full_name: str
    date_of_birth: Optional[str]
    age: Optional[int]
    sex: Optional[str]


@dataclass
class Patient:
    patient_id: int
    full_name: str
    date_of_birth: Optional[str] = None
    age: Optional[int] = None
    sex: Optional[str] = None
    optional_profile_fields: Optional[dict[str, Any]] = None
    user_id: Optional[int] = None
    created_at: Optional[str] = None

    def apply_profile(
        self,
        profile: ValidatedProfile,
        optional_profile_fields: Optional[dict[str, Any]] = None,
    ) -> None:
        self.full_name = profile.full_name
        self.date_of_birth = profile.date_of_birth
        self.age = profile.age
        self.sex = profile.sex
        if optional_profile_fields is not None:
            self.optional_profile_fields = optional_profile_fields or None
