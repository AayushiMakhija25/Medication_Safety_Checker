from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

STATUS_ACTIVE = "Active"
STATUS_DISCONTINUED = "Discontinued"


@dataclass
class PatientMedication:
    patient_medication_id: int
    patient_id: int
    medication_id: int
    product_name: str
    dose_value: float
    dose_unit: str
    frequency: str
    route: str
    start_date: str
    status: str = STATUS_ACTIVE
    generic_name: Optional[str] = None
    ingredient_id: Optional[int] = None
    ingredient_name: Optional[str] = None
    rxcui: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    end_date: Optional[str] = None
    prescriber: Optional[str] = None

    @property
    def is_active(self) -> bool:
        return self.status == STATUS_ACTIVE
