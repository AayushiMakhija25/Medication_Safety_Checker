"""Input validation helpers for Module 1."""

from __future__ import annotations

import re

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")


def validate_username(username: str) -> str:
    cleaned = (username or "").strip()
    if not cleaned:
        raise ValueError("Username is required.")
    if not _USERNAME_RE.fullmatch(cleaned):
        raise ValueError(
            "Username must be 3–32 characters and use letters, numbers, ., _, or -."
        )
    return cleaned


def validate_password(password: str) -> str:
    if password is None or password == "":
        raise ValueError("Password is required.")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")
    return password


def validate_full_name(full_name: str) -> str:
    cleaned = (full_name or "").strip()
    if not cleaned:
        raise ValueError("Full name is required.")
    if len(cleaned) < 2:
        raise ValueError("Full name must be at least 2 characters.")
    return cleaned
