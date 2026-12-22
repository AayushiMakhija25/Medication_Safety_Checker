"""Persistence for user accounts."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Optional

from src.models.user import User


@dataclass
class StoredUser:
    user: User
    password_hash: str


class UserRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def find_by_username(self, username: str) -> Optional[StoredUser]:
        row = self.connection.execute(
            """
            SELECT u.user_id, u.username, u.password_hash, u.role, u.is_active,
                   p.patient_id
            FROM users u
            LEFT JOIN patients p ON p.user_id = u.user_id
            WHERE lower(u.username) = lower(?)
            """,
            (username,),
        ).fetchone()
        if row is None:
            return None
        return StoredUser(
            user=User(
                user_id=row["user_id"],
                username=row["username"],
                role=row["role"],
                is_active=bool(row["is_active"]),
                patient_id=row["patient_id"],
            ),
            password_hash=row["password_hash"],
        )

    def insert(self, username: str, password_hash: str, role: str) -> User:
        cursor = self.connection.execute(
            """
            INSERT INTO users (username, password_hash, role, is_active)
            VALUES (?, ?, ?, 1)
            """,
            (username, password_hash, role),
        )
        return User(
            user_id=cursor.lastrowid,
            username=username,
            role=role,
            is_active=True,
        )
