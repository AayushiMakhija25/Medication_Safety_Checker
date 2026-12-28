"""Helpers shared by the reference import services."""

from __future__ import annotations

from typing import Optional

from src.database.audit_repository import AuditRepository
from src.exceptions import ImportValidationError, ValidationError
from src.services.auth_service import AuthService
from src.utils.validators import validate_record_id


class ImportAudit:
    def __init__(self, auth_service: AuthService):
        self.auth_service = auth_service
        self.audit_logs = AuditRepository(auth_service.connection)

    def record(self, action: str, entity_id: Optional[int] = None) -> None:
        user = self.auth_service.session.require_authenticated()
        self.audit_logs.record(
            action,
            user_id=user.user_id,
            entity_type="dataset_import",
            entity_id=entity_id,
        )


def clean_text(value) -> Optional[str]:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def missing_fields_message(record, fields: tuple[str, ...]) -> Optional[str]:
    missing = [name for name in fields if clean_text(getattr(record, name)) is None]
    if not missing:
        return None
    return f"Missing required fields: {', '.join(missing)}"


def parse_staging_id(value: int | str) -> int:
    try:
        return validate_record_id(value, "Staging ID")
    except ValidationError as error:
        raise ImportValidationError(str(error)) from error
