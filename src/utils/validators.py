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
ALLOWED_DOSE_UNITS = frozenset(
    {
        "mg",
        "mcg",
        "g",
        "ml",
        "units",
        "tablet",
        "tablets",
        "capsule",
        "capsules",
        "puff",
        "puffs",
    }
)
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
MIN_PRODUCT_NAME_LENGTH = 2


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


def validate_product_name(product_name: str) -> str:
    cleaned = _require_text(product_name, "Product name is required.")
    if len(cleaned) < MIN_PRODUCT_NAME_LENGTH:
        raise ValidationError(
            f"Product name must be at least {MIN_PRODUCT_NAME_LENGTH} characters."
        )
    return cleaned


def validate_dose_value(dose_value: float | str | None) -> float:
    if dose_value is None or str(dose_value).strip() == "":
        raise ValidationError("Dose value is required.")
    try:
        parsed = float(dose_value)
    except (TypeError, ValueError) as error:
        raise ValidationError("Dose value must be numeric.") from error
    if parsed <= 0:
        raise ValidationError("Dose value must be greater than zero.")
    return parsed


def validate_dose_unit(dose_unit: str) -> str:
    cleaned = _require_text(dose_unit, "Dose unit is required.").lower()
    if cleaned in ALLOWED_DOSE_UNITS:
        return cleaned
    allowed = ", ".join(sorted(ALLOWED_DOSE_UNITS))
    raise ValidationError(f"Dose unit must be one of: {allowed}.")


def validate_route(route: str) -> str:
    cleaned = _require_text(route, "Route is required.").lower()
    if cleaned in ALLOWED_ROUTES:
        return cleaned
    allowed = ", ".join(sorted(ALLOWED_ROUTES))
    raise ValidationError(f"Route must be one of: {allowed}.")


def validate_frequency(frequency: str) -> str:
    return _require_text(frequency, "Frequency is required.")


def validate_prescriber(prescriber: str) -> str:
    return _require_text(prescriber, "Prescriber is required.")


def validate_required_iso_date(value: str | None, field_name: str) -> str:
    cleaned = _validated_iso_date_text(value, field_name)
    if cleaned is None:
        raise ValidationError(f"{field_name} is required.")
    return cleaned


def validate_optional_iso_date(value: str | None, field_name: str) -> str | None:
    return _validated_iso_date_text(value, field_name)


def _validated_iso_date_text(value: str | None, field_name: str) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    cleaned = str(value).strip()
    try:
        datetime.strptime(cleaned, DATE_FORMAT)
    except ValueError as error:
        raise ValidationError(f"{field_name} must use YYYY-MM-DD.") from error
    return cleaned


def validate_medication_dates(
    start_date: str, end_date: str | None
) -> tuple[str, str | None]:
    validated_start = validate_required_iso_date(start_date, "Start date")
    validated_end = validate_optional_iso_date(end_date, "End date")
    if validated_end and validated_end < validated_start:
        raise ValidationError("End date cannot be earlier than start date.")
    return validated_start, validated_end


def validate_record_id(record_id: int | str, field_name: str) -> int:
    try:
        parsed = int(record_id)
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{field_name} must be a whole number.") from error
    if parsed <= 0:
        raise ValidationError(f"{field_name} must be a positive number.")
    return parsed


def _require_text(value: str, message: str) -> str:
    cleaned = (value or "").strip()
    if cleaned:
        return cleaned
    raise ValidationError(message)
