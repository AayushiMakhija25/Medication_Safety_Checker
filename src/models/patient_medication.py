from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

STATUS_ACTIVE = "Active"
STATUS_DISCONTINUED = "Discontinued"


@dataclass(frozen=True)
class MedicationDetails:
    product_name: str
    dose_value: float
    dose_unit: str
    frequency: str
    route: str
    start_date: str
    end_date: Optional[str]
    prescriber: str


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
    ingredient_rxcui: Optional[str] = None
    rxcui: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    end_date: Optional[str] = None
    prescriber: Optional[str] = None

    @property
    def ingredient_label(self) -> str:
        return self.ingredient_name or self.generic_name or self.product_name

    def apply_details(
        self,
        details: MedicationDetails,
        strength: Optional[str] = None,
        dosage_form: Optional[str] = None,
    ) -> None:
        self.product_name = details.product_name
        self.dose_value = details.dose_value
        self.dose_unit = details.dose_unit
        self.frequency = details.frequency
        self.route = details.route
        self.start_date = details.start_date
        self.end_date = details.end_date
        self.prescriber = details.prescriber
        if strength is not None:
            self.strength = strength
        if dosage_form is not None:
            self.dosage_form = dosage_form

    def apply_mapping(
        self, name: str, rxcui: Optional[str], ingredient_id: Optional[int]
    ) -> None:
        self.generic_name = name
        self.rxcui = rxcui
        self.ingredient_id = ingredient_id
        self.ingredient_name = name if ingredient_id else None
        self.ingredient_rxcui = rxcui if ingredient_id else None
