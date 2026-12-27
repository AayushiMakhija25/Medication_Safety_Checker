"""Persistence for audit log entries."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.screening_report import AuditEntry

AUDIT_HISTORY_LIMIT = 50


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

    def list_recent(self, limit: int = AUDIT_HISTORY_LIMIT) -> list[AuditEntry]:
        rows = self.connection.execute(
            """
            SELECT log_id, user_id, action, entity_type, entity_id, created_at
            FROM audit_logs
            ORDER BY created_at DESC, log_id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            AuditEntry(
                log_id=row["log_id"],
                user_id=row["user_id"],
                action=row["action"],
                entity_type=row["entity_type"],
                entity_id=row["entity_id"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
