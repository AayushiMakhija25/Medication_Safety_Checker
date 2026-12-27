import argparse

from src.cli.app_context import AppServices
from src.cli.app_menu import run_app_menu
from src.data.dosage_seed import seed_demo_dosage_rules
from src.data.loader import seed_datasets
from src.data.models import SeedSummary
from src.database.db_connection import get_connection, initialize_database
from src.services.auth_service import AuthService
from src.services.dosage_validator import DosageValidator
from src.services.duplicate_checker import DuplicateChecker
from src.services.import_service import ImportService
from src.services.interaction_checker import InteractionChecker
from src.services.medication_service import MedicationService
from src.services.patient_service import PatientService
from src.services.report_service import ReportService
from src.services.safety_analysis_service import SafetyAnalysisService
from src.utils.app_logging import configure_logging


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Medication Safety Checker")
    parser.add_argument(
        "--seed-datasets",
        action="store_true",
        help="Also seed RxNorm/openFDA/DDI dataset content (network required).",
    )
    return parser.parse_args()


def print_seed_summary(summary: SeedSummary) -> None:
    print(
        "Dataset seed complete: "
        f"{summary.dataset_sources} sources, "
        f"{summary.medications} medications, "
        f"{summary.dosage_rules} dosage rules, "
        f"{summary.high_priority_rules} high-priority rules, "
        f"{summary.ddi_corpus_rules} DDI-corpus demo rules."
    )


def build_app_services(connection) -> AppServices:
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    interactions = InteractionChecker(auth, patients)
    duplicates = DuplicateChecker(auth, patients)
    dosages = DosageValidator(auth, patients)
    return AppServices(
        auth=auth,
        patients=patients,
        medications=MedicationService(auth, patients),
        imports=ImportService(auth),
        interactions=interactions,
        duplicates=duplicates,
        dosages=dosages,
        analysis=SafetyAnalysisService(
            auth, patients, interactions, duplicates, dosages
        ),
        reports=ReportService(auth, patients),
    )


def main() -> None:
    configure_logging()
    args = parse_args()
    print("Welcome to Medication Safety Checker")

    tables = initialize_database()
    print("Database initialized successfully.")
    print(f"Tables: {', '.join(tables)}")

    connection = get_connection()
    app = build_app_services(connection)
    seed_demo_dosage_rules(connection)
    doctor = app.auth.ensure_default_doctor()
    print(
        f"Default doctor ready: username='{doctor.username}' "
        f"(change password in production)."
    )

    if args.seed_datasets:
        print("Seeding dataset sources...")
        print_seed_summary(seed_datasets(connection))

    try:
        run_app_menu(app)
    finally:
        app.auth.close()


if __name__ == "__main__":
    main()
