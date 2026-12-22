import pytest

from src.exceptions import ValidationError
from src.utils.validators import validate_full_name, validate_password, validate_username


def test_validate_username_trims_whitespace():
    assert validate_username("  ada  ") == "ada"


def test_validate_username_rejects_short_value():
    with pytest.raises(ValidationError):
        validate_username("ab")


def test_validate_password_rejects_short_value():
    with pytest.raises(ValidationError):
        validate_password("123")


def test_validate_full_name_requires_text():
    with pytest.raises(ValidationError):
        validate_full_name(" ")
