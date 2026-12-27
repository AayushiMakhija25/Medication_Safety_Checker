"""Screening history summaries and grouped safety reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.models.dosage import DosageCheckItem
from src.models.interaction import SCREENING_LIMITATION
from src.models.safety_alert import (
    CATEGORY_DOSAGE,
    CATEGORY_DUPLICATE,
    CATEGORY_INTERACTION,
    SafetyAlert,
)


@dataclass(frozen=True)
class AnalysisSummary:
    analysis_id: int
    patient_id: int
    analyzed_at: str
    active_medication_count: int
    alert_count: int
    dataset_version: Optional[str]


@dataclass(frozen=True)
class AuditEntry:
    log_id: int
    user_id: Optional[int]
    action: str
    entity_type: Optional[str]
    entity_id: Optional[int]
    created_at: str


@dataclass
class ScreeningReport:
    analysis: AnalysisSummary
    alerts: list[SafetyAlert] = field(default_factory=list)
    dosage_items: list[DosageCheckItem] = field(default_factory=list)
    unmapped_products: list[str] = field(default_factory=list)
    limitation_note: str = SCREENING_LIMITATION

    def sorted_alerts(self) -> list[SafetyAlert]:
        return sorted(self.alerts, key=lambda alert: alert.sort_key)

    def alerts_for(self, category: str) -> list[SafetyAlert]:
        return [alert for alert in self.sorted_alerts() if alert.category == category]

    def grouped_alerts(self) -> dict[str, list[SafetyAlert]]:
        return {
            CATEGORY_INTERACTION: self.alerts_for(CATEGORY_INTERACTION),
            CATEGORY_DUPLICATE: self.alerts_for(CATEGORY_DUPLICATE),
            CATEGORY_DOSAGE: self.alerts_for(CATEGORY_DOSAGE),
        }
