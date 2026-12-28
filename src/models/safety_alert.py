"""Stored safety alerts and review status values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

SEVERITY_NOT_SUPPLIED = "Severity not supplied by dataset"
SCREENING_LIMITATION = (
    "Absence of an alert does not prove the medication list is safe."
)
CATEGORY_INTERACTION = "interaction"
CATEGORY_DUPLICATE = "duplicate_ingredient"
CATEGORY_DOSAGE = "dosage"
REVIEW_OPEN = "open"
REVIEW_ACKNOWLEDGED = "acknowledged"
CATEGORY_ORDER = {
    CATEGORY_INTERACTION: 0,
    CATEGORY_DUPLICATE: 1,
    CATEGORY_DOSAGE: 2,
}
SEVERITY_ORDER = {
    "high": 0,
    "moderate": 1,
    "low": 2,
}
UNRANKED_SEVERITY = 50
UNRANKED_CATEGORY = 99


@dataclass(frozen=True)
class SafetyAlert:
    alert_id: int
    analysis_id: int
    category: str
    severity: Optional[str]
    rule_id: Optional[str]
    message: str
    source_url: Optional[str]
    review_status: Optional[str]
    review_note: Optional[str]

    @property
    def severity_label(self) -> str:
        return self.severity or SEVERITY_NOT_SUPPLIED

    @property
    def sort_key(self) -> tuple[bool, int, int, int]:
        severity_rank = (
            SEVERITY_ORDER.get(self.severity.lower(), UNRANKED_SEVERITY)
            if self.severity
            else 0
        )
        return (
            not self.severity,
            severity_rank,
            CATEGORY_ORDER.get(self.category, UNRANKED_CATEGORY),
            self.alert_id,
        )
