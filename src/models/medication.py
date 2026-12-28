from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Medication:
    medication_id: int
    product_name: str
    generic_name: Optional[str] = None
    ingredient_id: Optional[int] = None
    rxcui: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    route: Optional[str] = None
