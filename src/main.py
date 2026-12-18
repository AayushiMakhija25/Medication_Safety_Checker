import argparse

from src.cli.auth_menu import run_auth_menu
from src.data.loader import seed_datasets
from src.database.db_connection import get_connection, initialize_database
from src.services.auth_service import AuthService
from src.services.patient_service import PatientService


def _migrate_patients_user_id(connection) -> None:
    columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(patients)").fetchall()
    }
    if "user_id" not in columns:
        connection.execute("ALTER TABLE patients ADD COLUMN user_id INTEGER")
        connection.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Medication Safety Checker")
    parser.add_argument(
        "--seed-datasets",
        action="store_true",
        help="Also seed RxNorm/openFDA/DDI dataset content (network required).",
    )
    args = parser.parse_args()

    print("Welcome to Medication Safety Checker")
    initialize_database()

    connection = get_connection()
    _migrate_patients_user_id(connection)

    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    doctor = auth.ensure_default_doctor()
    print(
        f"Default doctor ready: username='{doctor.username}' "
        f"(change password in production)."
    )

    if args.seed_datasets:
        print("Seeding dataset sources...")
        summary = seed_datasets(connection=connection)
        print(
            "Dataset seed complete: "
            f"{summary['dataset_sources']} sources, "
            f"{summary['medications']} medications, "
            f"{summary['dosage_rules']} dosage rules, "
            f"{summary['high_priority_rules']} high-priority rules, "
            f"{summary['ddi_corpus_rules']} DDI-corpus demo rules."
        )

    try:
        run_auth_menu(auth, patients)
    finally:
        auth.close()


if __name__ == "__main__":
    main()
