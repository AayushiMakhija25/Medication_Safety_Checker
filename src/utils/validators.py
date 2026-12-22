"""Input validation for authentication and patient registration."""

from __future__ import annotations

import re

from src.exceptions import ValidationError

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
MIN_PASSWORD_LENGTH = 6
MIN_FULL_NAME_LENGTH = 2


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


def _require_text(value: str, message: str) -> str:
    cleaned = (value or "").strip()
    if cleaned:
        return cleaned
    raise ValidationError(message)
