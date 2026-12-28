"""Input validation for authentication, patient profiles, and medications."""

from __future__ import annotations

import math
import re
from datetime import date, datetime

from src.exceptions import ValidationError
from src.utils.dose_units import UNIT_ALIASES

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
DATE_FORMAT = "%Y-%m-%d"
MIN_PASSWORD_LENGTH = 6
MIN_FULL_NAME_LENGTH = 2
MIN_PRODUCT_NAME_LENGTH = 2
MAX_REVIEW_NOTE_LENGTH = 500
MIN_AGE = 0
MAX_AGE = 120
ALLOWED_SEX_VALUES = frozenset({"female", "male", "other", "unspecified"})
ALLOWED_DOSE_UNITS = frozenset(UNIT_ALIASES)
ALLOWED_ROUTES = frozenset(
    {
        "oral",
        "intravenous",
        "intramuscular",
        "subcutaneous",
        "topical",
        "inhalation",
        "ophthalmic",
        "otic",
        "nasal",
        "rectal",
    }
)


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
    cleaned = validate_optional_iso_date(date_of_birth, "Date of birth")
    if cleaned is None:
        return None

    parsed = _parse_date(cleaned)
    if parsed > date.today():
        raise ValidationError("Date of birth cannot be in the future.")
    validate_age(_age_on(parsed, date.today()))
    return cleaned


def validate_age(age: int | str | None) -> int | None:
    if _is_blank(age):
        return None
    parsed = _whole_number(age, "Age")
    if parsed < MIN_AGE or parsed > MAX_AGE:
        raise ValidationError(f"Age must be between {MIN_AGE} and {MAX_AGE}.")
    return parsed


def validate_sex(sex: str | None) -> str | None:
    if _is_blank(sex):
        return None
    cleaned = str(sex).strip().lower()
    if cleaned in ALLOWED_SEX_VALUES:
        return cleaned
    raise ValidationError("Sex must be female, male, other, or unspecified.")


def validate_patient_id(patient_id: int | str) -> int:
    return validate_record_id(patient_id, "Patient ID")


def require_birth_details(date_of_birth: str | None, age: int | None) -> None:
    if date_of_birth or age is not None:
        return
    raise ValidationError("Provide a date of birth or an age.")


def age_from_date_of_birth(date_of_birth: str) -> int:
    return _age_on(_parse_date(date_of_birth), date.today())


def validate_product_name(product_name: str) -> str:
    cleaned = _require_text(product_name, "Product name is required.")
    if len(cleaned) < MIN_PRODUCT_NAME_LENGTH:
        raise ValidationError(
            f"Product name must be at least {MIN_PRODUCT_NAME_LENGTH} characters."
        )
    return cleaned


def validate_dose_value(dose_value: float | str | None) -> float:
    if _is_blank(dose_value):
        raise ValidationError("Dose value is required.")
    try:
        parsed = float(dose_value)
    except (TypeError, ValueError) as error:
        raise ValidationError("Dose value must be numeric.") from error
    if not math.isfinite(parsed):
        raise ValidationError("Dose value must be a finite number.")
    if parsed <= 0:
        raise ValidationError("Dose value must be greater than zero.")
    return parsed


def validate_dose_unit(dose_unit: str) -> str:
    return _require_choice(dose_unit, "Dose unit", ALLOWED_DOSE_UNITS)


def validate_route(route: str) -> str:
    return _require_choice(route, "Route", ALLOWED_ROUTES)


def validate_frequency(frequency: str) -> str:
    return _require_text(frequency, "Frequency is required.")


def validate_prescriber(prescriber: str) -> str:
    return _require_text(prescriber, "Prescriber is required.")


def validate_review_note(review_note: str) -> str:
    cleaned = _require_text(review_note, "Review note is required.")
    if len(cleaned) > MAX_REVIEW_NOTE_LENGTH:
        raise ValidationError(
            f"Review note must be {MAX_REVIEW_NOTE_LENGTH} characters or fewer."
        )
    return cleaned


def validate_medication_dates(
    start_date: str, end_date: str | None
) -> tuple[str, str | None]:
    validated_start = validate_required_iso_date(start_date, "Start date")
    validated_end = validate_optional_iso_date(end_date, "End date")
    if validated_end and _parse_date(validated_end) < _parse_date(validated_start):
        raise ValidationError("End date cannot be earlier than start date.")
    return validated_start, validated_end


def validate_required_iso_date(value: str | None, field_name: str) -> str:
    cleaned = validate_optional_iso_date(value, field_name)
    if cleaned is None:
        raise ValidationError(f"{field_name} is required.")
    return cleaned


def validate_optional_iso_date(value: str | None, field_name: str) -> str | None:
    if _is_blank(value):
        return None
    cleaned = str(value).strip()
    try:
        _parse_date(cleaned)
    except ValueError as error:
        raise ValidationError(f"{field_name} must use YYYY-MM-DD.") from error
    return cleaned


def validate_record_id(record_id: int | str, field_name: str) -> int:
    parsed = _whole_number(record_id, field_name)
    if parsed <= 0:
        raise ValidationError(f"{field_name} must be a positive number.")
    return parsed


def _parse_date(value: str) -> date:
    return datetime.strptime(value, DATE_FORMAT).date()


def _age_on(born: date, today: date) -> int:
    years = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        years -= 1
    return years


def _whole_number(value: int | str, field_name: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{field_name} must be a whole number.") from error


def _require_choice(value: str, field_name: str, allowed: frozenset[str]) -> str:
    cleaned = _require_text(value, f"{field_name} is required.").lower()
    if cleaned in allowed:
        return cleaned
    choices = ", ".join(sorted(allowed))
    raise ValidationError(f"{field_name} must be one of: {choices}.")


def _require_text(value: str, message: str) -> str:
    cleaned = (value or "").strip()
    if cleaned:
        return cleaned
    raise ValidationError(message)


def _is_blank(value) -> bool:
    return value is None or str(value).strip() == ""
