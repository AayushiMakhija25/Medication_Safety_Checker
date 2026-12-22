"""Input validation for authentication and patient profiles."""

from __future__ import annotations

import re
from datetime import date, datetime

from src.exceptions import ValidationError

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
DATE_FORMAT = "%Y-%m-%d"
MIN_PASSWORD_LENGTH = 6
MIN_FULL_NAME_LENGTH = 2
MIN_AGE = 0
MAX_AGE = 120
ALLOWED_SEX_VALUES = frozenset({"female", "male", "other", "unspecified"})


def validate_username(username: str) -> str:
    cleaned = _require_text(username, "Username is required.")
    if USERNAME_PATTERN.fullmatch(cleaned):
        return cleaned
    raise ValidationError(
        "Username must be 3–32 characters and use letters, numbers, ., _, or -."
    )


def validate_password(password: str) -> str:
    if password is None or password == "":
        raise ValidationError("Password is required.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
        )
    return password


def validate_full_name(full_name: str) -> str:
    cleaned = _require_text(full_name, "Full name is required.")
    if len(cleaned) < MIN_FULL_NAME_LENGTH:
        raise ValidationError(
            f"Full name must be at least {MIN_FULL_NAME_LENGTH} characters."
        )
    return cleaned


def validate_date_of_birth(date_of_birth: str | None) -> str | None:
    if date_of_birth is None or str(date_of_birth).strip() == "":
        return None

    cleaned = str(date_of_birth).strip()
    try:
        parsed = datetime.strptime(cleaned, DATE_FORMAT).date()
    except ValueError as error:
        raise ValidationError("Date of birth must use YYYY-MM-DD.") from error

    if parsed > date.today():
        raise ValidationError("Date of birth cannot be in the future.")

    age = _age_on(parsed, date.today())
    validate_age(age)
    return cleaned


def validate_age(age: int | str | None) -> int | None:
    if age is None or str(age).strip() == "":
        return None
    try:
        parsed = int(age)
    except (TypeError, ValueError) as error:
        raise ValidationError("Age must be a whole number.") from error
    if parsed < MIN_AGE or parsed > MAX_AGE:
        raise ValidationError(f"Age must be between {MIN_AGE} and {MAX_AGE}.")
    return parsed


def validate_sex(sex: str | None) -> str | None:
    if sex is None or str(sex).strip() == "":
        return None
    cleaned = str(sex).strip().lower()
    if cleaned in ALLOWED_SEX_VALUES:
        return cleaned
    raise ValidationError("Sex must be female, male, other, or unspecified.")


def validate_patient_id(patient_id: int | str) -> int:
    try:
        parsed = int(patient_id)
    except (TypeError, ValueError) as error:
        raise ValidationError("Patient ID must be a whole number.") from error
    if parsed <= 0:
        raise ValidationError("Patient ID must be a positive number.")
    return parsed


def require_birth_details(date_of_birth: str | None, age: int | None) -> None:
    if date_of_birth or age is not None:
        return
    raise ValidationError("Provide a date of birth or an age.")


def age_from_date_of_birth(date_of_birth: str) -> int:
    parsed = datetime.strptime(date_of_birth, DATE_FORMAT).date()
    return _age_on(parsed, date.today())


def _age_on(born: date, today: date) -> int:
    years = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        years -= 1
    return years


def _require_text(value: str, message: str) -> str:
    cleaned = (value or "").strip()
    if cleaned:
        return cleaned
    raise ValidationError(message)
