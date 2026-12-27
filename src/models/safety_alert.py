"""Stored safety alerts and review status values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

SEVERITY_NOT_SUPPLIED = "Severity not supplied by dataset"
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
        if self.severity:
            return self.severity
        return SEVERITY_NOT_SUPPLIED

    @property
    def sort_key(self) -> tuple[int, int, int, int]:
        if self.severity:
            severity_rank = SEVERITY_ORDER.get(self.severity.lower(), 50)
            return (
                0,
                severity_rank,
                CATEGORY_ORDER.get(self.category, 99),
                self.alert_id,
            )
        return (1, 0, CATEGORY_ORDER.get(self.category, 99), self.alert_id)
