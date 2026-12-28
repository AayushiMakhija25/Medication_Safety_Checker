"""Combined medication safety analysis and stored report assembly."""

from __future__ import annotations

from typing import Optional

from src.exceptions import AnalysisNotFoundError
from src.models.screening_report import ScreeningReport
from src.services.auth_service import AuthService
from src.services.dosage_validator import DosageValidator
from src.services.duplicate_checker import DuplicateChecker
from src.services.interaction_checker import InteractionChecker
from src.services.patient_service import PatientService
from src.services.screening_access import ScreeningAccess
from src.services.screening_support import CheckRecorder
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
        self.access = ScreeningAccess(auth_service, patient_service)
        self.recorder = CheckRecorder(self.access)
        self.analyses = self.recorder.analyses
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
        analysis_id = self.recorder.store_combined(
            interaction_result, duplicate_result, dosage_result
        )

        analysis = self.analyses.find_analysis(analysis_id)
        if analysis is None:
            raise AnalysisNotFoundError(
                f"Safety analysis {analysis_id} was not stored."
            )
        get_logger().info(
            "Safety analysis %s stored for patient %s with %s alerts.",
            analysis_id,
            resolved_id,
            analysis.alert_count,
        )
        return ScreeningReport(
            analysis=analysis,
            alerts=self.analyses.list_alerts_for_analysis(analysis_id),
            dosage_items=dosage_result.items,
            unmapped_products=interaction_result.unmapped_products,
        )
