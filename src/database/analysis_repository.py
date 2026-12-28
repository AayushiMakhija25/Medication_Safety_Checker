"""Persistence for screening history and generated findings."""

from __future__ import annotations

import sqlite3
from typing import Optional

from src.models.dosage import DosageCheckItem
from src.models.duplicate import DuplicateFinding
from src.models.interaction import InteractionFinding
from src.models.safety_alert import (
    CATEGORY_DOSAGE,
    CATEGORY_DUPLICATE,
    CATEGORY_INTERACTION,
    REVIEW_ACKNOWLEDGED,
    REVIEW_OPEN,
    SafetyAlert,
)
from src.models.screening_report import AnalysisSummary

_ANALYSIS_SELECT = """
    SELECT analysis_id, patient_id, analyzed_at, active_medication_count,
           alert_count, dataset_version
    FROM analysis_history
"""
_ALERT_SELECT = """
    SELECT alert_id, analysis_id, category, severity, rule_id, message,
           source_url, review_status, review_note
    FROM safety_alerts
"""


class AnalysisRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def insert_analysis(
        self,
        *,
        patient_id: int,
        active_medication_count: int,
        alert_count: int,
        dataset_version: Optional[str],
    ) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO analysis_history (
                patient_id, active_medication_count, alert_count, dataset_version
            ) VALUES (?, ?, ?, ?)
            """,
            (patient_id, active_medication_count, alert_count, dataset_version),
        )
        return cursor.lastrowid

    def find_analysis(self, analysis_id: int) -> Optional[AnalysisSummary]:
        row = self.connection.execute(
            _ANALYSIS_SELECT + " WHERE analysis_id = ?", (analysis_id,)
        ).fetchone()
        return _row_to_analysis(row) if row else None

    def list_analyses_for_patient(self, patient_id: int) -> list[AnalysisSummary]:
        rows = self.connection.execute(
            _ANALYSIS_SELECT
            + " WHERE patient_id = ? ORDER BY analyzed_at DESC, analysis_id DESC",
            (patient_id,),
        ).fetchall()
        return [_row_to_analysis(row) for row in rows]

    def insert_interaction_alert(
        self, analysis_id: int, finding: InteractionFinding
    ) -> int:
        return self._insert_alert(
            analysis_id=analysis_id,
            category=CATEGORY_INTERACTION,
            severity=finding.rule.severity_if_sourced,
            rule_id=str(finding.rule.rule_id),
            message=finding.alert_message,
            source_url=finding.rule.source_url,
        )

    def insert_duplicate_alert(
        self, analysis_id: int, finding: DuplicateFinding
    ) -> int:
        return self._insert_alert(
            analysis_id=analysis_id,
            category=CATEGORY_DUPLICATE,
            rule_id=finding.rule_id,
            message=finding.alert_message,
        )

    def insert_dosage_alert(self, analysis_id: int, finding: DosageCheckItem) -> int:
        return self._insert_alert(
            analysis_id=analysis_id,
            category=CATEGORY_DOSAGE,
            rule_id=str(finding.rule.dosage_rule_id),
            message=finding.alert_message,
            source_url=finding.rule.source_url,
        )

    def list_alerts_for_analysis(self, analysis_id: int) -> list[SafetyAlert]:
        rows = self.connection.execute(
            _ALERT_SELECT + " WHERE analysis_id = ? ORDER BY alert_id",
            (analysis_id,),
        ).fetchall()
        return [_row_to_alert(row) for row in rows]

    def find_alert(self, alert_id: int) -> Optional[SafetyAlert]:
        row = self.connection.execute(
            _ALERT_SELECT + " WHERE alert_id = ?", (alert_id,)
        ).fetchone()
        return _row_to_alert(row) if row else None

    def acknowledge_alert(self, alert_id: int) -> None:
        self.connection.execute(
            "UPDATE safety_alerts SET review_status = ? WHERE alert_id = ?",
            (REVIEW_ACKNOWLEDGED, alert_id),
        )

    def record_review_note(self, alert_id: int, review_note: str) -> None:
        self.connection.execute(
            "UPDATE safety_alerts SET review_note = ? WHERE alert_id = ?",
            (review_note, alert_id),
        )

    def _insert_alert(
        self,
        *,
        analysis_id: int,
        category: str,
        rule_id: str,
        message: str,
        severity: Optional[str] = None,
        source_url: Optional[str] = None,
    ) -> int:
        cursor = self.connection.execute(
            """
            INSERT INTO safety_alerts (
                analysis_id, category, severity, rule_id, message,
                source_url, review_status, review_note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
            """,
            (
                analysis_id,
                category,
                severity,
                rule_id,
                message,
                source_url,
                REVIEW_OPEN,
            ),
        )
        return cursor.lastrowid


def _row_to_analysis(row: sqlite3.Row) -> AnalysisSummary:
    return AnalysisSummary(
        analysis_id=row["analysis_id"],
        patient_id=row["patient_id"],
        analyzed_at=row["analyzed_at"],
        active_medication_count=row["active_medication_count"],
        alert_count=row["alert_count"],
        dataset_version=row["dataset_version"],
    )


def _row_to_alert(row: sqlite3.Row) -> SafetyAlert:
    return SafetyAlert(
        alert_id=row["alert_id"],
        analysis_id=row["analysis_id"],
        category=row["category"],
        severity=row["severity"],
        rule_id=row["rule_id"],
        message=row["message"],
        source_url=row["source_url"],
        review_status=row["review_status"],
        review_note=row["review_note"],
    )
