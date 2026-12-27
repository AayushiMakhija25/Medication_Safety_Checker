"""Stored ingredient identity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class StoredIngredient:
    ingredient_id: int
    name: str
    rxcui: Optional[str] = None
