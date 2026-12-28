"""Persistence for stored ingredients."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.ingredient import StoredIngredient

_INGREDIENT_SELECT = "SELECT ingredient_id, name, rxcui FROM ingredients"


class IngredientRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def find_by_id(self, ingredient_id: int) -> Optional[StoredIngredient]:
        return self._find_one("ingredient_id = ?", ingredient_id)

    def find_by_name(self, name: str) -> Optional[StoredIngredient]:
        return self._find_one("lower(name) = lower(?)", name)

    def find_by_rxcui(self, rxcui: str) -> Optional[StoredIngredient]:
        return self._find_one("rxcui = ?", rxcui)

    def ensure(self, name: str, rxcui: Optional[str]) -> int:
        existing = self.find_by_name(name)
        rxcui_owner = self.find_by_rxcui(rxcui) if rxcui else None
        if existing is not None:
            if rxcui and rxcui_owner is None and existing.rxcui is None:
                self.connection.execute(
                    "UPDATE ingredients SET rxcui = ? WHERE ingredient_id = ?",
                    (rxcui, existing.ingredient_id),
                )
            return existing.ingredient_id
        if rxcui_owner is not None:
            return rxcui_owner.ingredient_id
        cursor = self.connection.execute(
            "INSERT INTO ingredients (name, rxcui) VALUES (?, ?)",
            (name, rxcui),
        )
        return cursor.lastrowid

    def _find_one(self, condition: str, value) -> Optional[StoredIngredient]:
        row = self.connection.execute(
            f"{_INGREDIENT_SELECT} WHERE {condition}", (value,)
        ).fetchone()
        if row is None:
            return None
        return StoredIngredient(
            ingredient_id=row["ingredient_id"],
            name=row["name"],
            rxcui=row["rxcui"],
        )
