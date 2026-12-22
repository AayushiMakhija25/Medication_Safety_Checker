"""Password hashing with PBKDF2-SHA256."""

from __future__ import annotations

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 120_000
SALT_BYTES = 16
HASH_PARTS = 4


def hash_password(password: str) -> str:
    salt = secrets.token_hex(SALT_BYTES)
    digest = _digest(password, salt, ITERATIONS)
    return f"{ALGORITHM}${ITERATIONS}${salt}${digest}"


def verify_password(password: str, password_hash: str) -> bool:
    parsed = _parse_hash(password_hash)
    if parsed is None:
        return False

    iterations, salt, expected_digest = parsed
    actual_digest = _digest(password, salt, iterations)
    return hmac.compare_digest(actual_digest, expected_digest)


def _digest(password: str, salt: str, iterations: int) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()


def _parse_hash(password_hash: str) -> tuple[int, str, str] | None:
    parts = password_hash.split("$", HASH_PARTS - 1)
    if len(parts) != HASH_PARTS:
        return None

    algorithm, iterations_text, salt, expected_digest = parts
    if algorithm != ALGORITHM:
        return None

    try:
        iterations = int(iterations_text)
    except ValueError:
        return None

    return iterations, salt, expected_digest
