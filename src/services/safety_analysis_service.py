"""Combined medication safety analysis and stored report assembly."""

from __future__ import annotations

from typing import Optional

from src.data.sources import DATASET_VERSION
from src.database.analysis_repository import AnalysisRepository
from src.exceptions import AnalysisNotFoundError
from src.models.dosage import STATUS_OUT_OF_RANGE
from src.models.interaction import InteractionFinding
from src.models.screening_report import ScreeningReport
from src.services.auth_service import AuthService
from src.services.dosage_validator import DosageValidator
from src.services.duplicate_checker import DuplicateChecker
from src.services.interaction_checker import InteractionChecker
from src.services.patient_service import PatientService
from src.services.screening_access import ScreeningAccess
from src.utils.app_logging import get_logger


class SafetyAnalysisService:
    def __init__(
        self,
        auth_service: AuthService,
        patient_service: PatientService,
        interactions: InteractionChecker,
        duplicates: DuplicateChecker,
        dosages: DosageValidator,
    ):
        self.connection = auth_service.connection
        self.analyses = AnalysisRepository(self.connection)
        self.access = ScreeningAccess(auth_service, patient_service)
        self.interactions = interactions
        self.duplicates = duplicates
        self.dosages = dosages

    def run_safety_analysis(
        self, patient_id: Optional[int | str] = None
    ) -> ScreeningReport:
        resolved_id = self.access.resolve_patient_id(patient_id)
        interaction_result = self.interactions.evaluate_interactions(resolved_id)
        duplicate_result = self.duplicates.evaluate_duplicates(resolved_id)
        dosage_result = self.dosages.evaluate_dosages(resolved_id)
        alert_count = (
            len(interaction_result.findings)
            + len(duplicate_result.findings)
            + len(dosage_result.findings)
        )
        analysis_id = self.analyses.insert_analysis(
            patient_id=resolved_id,
            active_medication_count=interaction_result.active_medication_count,
            alert_count=alert_count,
            dataset_version=_dataset_version(interaction_result.findings),
        )
        for finding in interaction_result.findings:
            self.analyses.insert_interaction_alert(analysis_id, finding)
        for finding in duplicate_result.findings:
            self.analyses.insert_duplicate_alert(analysis_id, finding)
        for item in dosage_result.items:
            if item.status == STATUS_OUT_OF_RANGE:
                self.analyses.insert_dosage_alert(analysis_id, item)

        self.access.audit("run_safety_analysis", resolved_id)
        self.connection.commit()
        get_logger().info(
            "Safety analysis %s stored for patient %s with %s alerts.",
            analysis_id,
            resolved_id,
            alert_count,
        )
        analysis = self.analyses.find_analysis(analysis_id)
        if analysis is None:
            raise AnalysisNotFoundError(f"Safety analysis {analysis_id} was not stored.")
        return ScreeningReport(
            analysis=analysis,
            alerts=self.analyses.list_alerts_for_analysis(analysis_id),
            dosage_items=dosage_result.items,
            unmapped_products=_unique_unmapped(
                interaction_result.unmapped_products,
                duplicate_result.unmapped_products,
            ),
        )


def _dataset_version(findings: list[InteractionFinding]) -> str:
    versions = [
        finding.dataset_version for finding in findings if finding.dataset_version
    ]
    return versions[0] if versions else DATASET_VERSION


def _unique_unmapped(*groups: list[str]) -> list[str]:
    seen: list[str] = []
    for group in groups:
        for product_name in group:
            if product_name not in seen:
                seen.append(product_name)
    return seen
