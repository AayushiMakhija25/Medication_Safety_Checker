"""Helpers shared by the screening services."""

from __future__ import annotations

from typing import Callable

from src.data.sources import DATASET_VERSION
from src.database.analysis_repository import AnalysisRepository
from src.models.dosage import DosageCheckResult
from src.models.duplicate import DuplicateCheckResult
from src.models.interaction import InteractionCheckResult, InteractionFinding
from src.models.patient_medication import PatientMedication
from src.services.screening_access import ScreeningAccess

CheckResult = InteractionCheckResult | DuplicateCheckResult | DosageCheckResult
AlertWriter = tuple[CheckResult, Callable]


class CheckRecorder:
    def __init__(self, access: ScreeningAccess):
        self.access = access
        self.connection = access.connection
        self.analyses = AnalysisRepository(self.connection)

    def store_interactions(self, result: InteractionCheckResult) -> None:
        self._store(
            result,
            self.analyses.insert_interaction_alert,
            "run_interaction_check",
            dataset_version_for(result.findings),
        )

    def store_duplicates(self, result: DuplicateCheckResult) -> None:
        self._store(
            result, self.analyses.insert_duplicate_alert, "run_duplicate_check"
        )

    def store_dosages(self, result: DosageCheckResult) -> None:
        self._store(result, self.analyses.insert_dosage_alert, "run_dosage_check")

    def store_combined(
        self,
        interactions: InteractionCheckResult,
        duplicates: DuplicateCheckResult,
        dosages: DosageCheckResult,
    ) -> int:
        writers = [
            (interactions, self.analyses.insert_interaction_alert),
            (duplicates, self.analyses.insert_duplicate_alert),
            (dosages, self.analyses.insert_dosage_alert),
        ]
        return self._write(
            writers, "run_safety_analysis", dataset_version_for(interactions.findings)
        )

    def _store(
        self,
        result: CheckResult,
        insert_alert: Callable,
        audit_action: str,
        dataset_version: str = DATASET_VERSION,
    ) -> None:
        analysis_id = self._write(
            [(result, insert_alert)], audit_action, dataset_version
        )
        result.analysis_id = analysis_id
        result.stored_alerts = self.analyses.list_alerts_for_analysis(analysis_id)

    def _write(
        self, writers: list[AlertWriter], audit_action: str, dataset_version: str
    ) -> int:
        first, _insert = writers[0]
        with self.connection:
            analysis_id = self.analyses.insert_analysis(
                patient_id=first.patient_id,
                active_medication_count=first.active_medication_count,
                alert_count=sum(len(result.findings) for result, _ in writers),
                dataset_version=dataset_version,
            )
            for result, insert_alert in writers:
                for finding in result.findings:
                    insert_alert(analysis_id, finding)
            self.access.audit(audit_action, first.patient_id)
        return analysis_id


def mapped_records(records: list[PatientMedication]) -> list[PatientMedication]:
    return [record for record in records if record.ingredient_id is not None]


def unmapped_products(records: list[PatientMedication]) -> list[str]:
    return [record.product_name for record in records if record.ingredient_id is None]


def dataset_version_for(findings: list[InteractionFinding]) -> str:
    for finding in findings:
        if finding.rule.version:
            return finding.rule.version
    return DATASET_VERSION
