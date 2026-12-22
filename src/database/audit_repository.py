"""Persistence for audit log entries."""

from __future__ import annotations

import sqlite3
from typing import Optional


class AuditRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def record(
        self,
        action: str,
        *,
        user_id: Optional[int] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO audit_logs (user_id, action, entity_type, entity_id)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, action, entity_type, entity_id),
        )
