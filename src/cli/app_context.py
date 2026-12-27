"""Application services shared by console menus."""

from __future__ import annotations

from dataclasses import dataclass

from src.services.auth_service import AuthService
from src.services.dosage_validator import DosageValidator
from src.services.duplicate_checker import DuplicateChecker
from src.services.import_service import ImportService
from src.services.interaction_checker import InteractionChecker
from src.services.medication_service import MedicationService
from src.services.patient_service import PatientService
from src.services.report_service import ReportService
from src.services.safety_analysis_service import SafetyAnalysisService


@dataclass
class AppServices:
    auth: AuthService
    patients: PatientService
    medications: MedicationService
    imports: ImportService
    interactions: InteractionChecker
    duplicates: DuplicateChecker
    dosages: DosageValidator
    analysis: SafetyAnalysisService
    reports: ReportService
