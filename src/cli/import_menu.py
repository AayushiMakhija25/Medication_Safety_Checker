"""Console actions for reference import, mapping review, and rule activation."""

from __future__ import annotations

from dataclasses import asdict

from src.cli.prompts import prompt_user
from src.data.sources import DATASET_VERSION
from src.exceptions import (
    ExternalSourceError,
    ImportValidationError,
    StagingRecordNotFoundError,
)
from src.models.import_staging import (
    ActivatedRuleSummary,
    InteractionImportCounts,
    InteractionStagingRecord,
    MedicationImportCounts,
    MedicationStagingRecord,
    RuleValidationCounts,
)
from src.services.import_service import ImportService


def show_import_menu(imports: ImportService) -> None:
    while True:
        print("\n========== REFERENCE IMPORT ==========")
        print("1. Import sample medication references")
        print("2. Import a medication reference record")
        print("3. List unresolved or ambiguous mappings")
        print("4. Approve a mapping")
        print("5. Leave a mapping unresolved")
        print("6. Import high-priority interaction subset")
        print("7. Import DDI corpus demo subset")
        print("8. Validate staged interaction rules")
        print("9. List staged interaction rules")
        print("10. Review a staged rule")
        print("11. Activate a reviewed rule")
        print("12. List activated rules")
        print("13. Back")
        choice = prompt_user("Enter choice: ")
        if choice == "1":
            _run(lambda: _print_counts(imports.import_sample_medication_references()))
        elif choice == "2":
            import_medication_record(imports)
        elif choice == "3":
            list_unresolved_mappings(imports)
        elif choice == "4":
            approve_mapping(imports)
        elif choice == "5":
            leave_mapping_unresolved(imports)
        elif choice == "6":
            _run(lambda: _print_counts(imports.import_high_priority_subset()))
        elif choice == "7":
            _run(lambda: _print_counts(imports.import_ddi_corpus_subset()))
        elif choice == "8":
            _run(lambda: _print_counts(imports.validate_staged_rules()))
        elif choice == "9":
            list_staged_rules(imports)
        elif choice == "10":
            review_staged_rule(imports)
        elif choice == "11":
            activate_rule(imports)
        elif choice == "12":
            list_active_rules(imports)
        elif choice == "13":
            return
        else:
            print("Invalid option.")


def import_medication_record(imports: ImportService) -> None:
    record = {
        "product_name": prompt_user("Product name: "),
        "generic_name": prompt_user("Generic name (optional): ") or None,
        "ingredient_name": prompt_user("Ingredient name (optional): ") or None,
        "rxcui": prompt_user("RxCUI (optional): ") or None,
        "source_name": prompt_user("Source name: "),
        "source_record_id": prompt_user("Source record ID (optional): ") or None,
        "dataset_version": prompt_user(f"Dataset version [{DATASET_VERSION}]: ")
        or DATASET_VERSION,
    }
    _run(lambda: _print_counts(imports.import_medication_references([record])))


def list_unresolved_mappings(imports: ImportService) -> None:
    _run(lambda: _print_mapping_rows(imports.list_unresolved_mappings()))


def approve_mapping(imports: ImportService) -> None:
    try:
        approved = imports.approve_mapping(
            prompt_user("Staging ID: "),
            ingredient_name=prompt_user("Approved ingredient name: "),
            rxcui=prompt_user("RxCUI (optional): ") or None,
        )
    except (ImportValidationError, StagingRecordNotFoundError, PermissionError) as error:
        print(error)
        return
    print(
        f"Mapping approved for {approved.product_name} -> "
        f"{approved.ingredient_name}"
    )


def leave_mapping_unresolved(imports: ImportService) -> None:
    try:
        record = imports.leave_mapping_unresolved(prompt_user("Staging ID: "))
    except (ImportValidationError, StagingRecordNotFoundError, PermissionError) as error:
        print(error)
        return
    print(f"Staging ID {record.staging_id} left unresolved.")


def list_staged_rules(imports: ImportService) -> None:
    _run(lambda: _print_staged_rules(imports.list_staged_rules()))


def review_staged_rule(imports: ImportService) -> None:
    try:
        record = imports.review_staged_rule(prompt_user("Staging ID: "))
    except (ImportValidationError, StagingRecordNotFoundError, PermissionError) as error:
        print(error)
        return
    print(f"Staging ID {record.staging_id} marked reviewed.")


def activate_rule(imports: ImportService) -> None:
    try:
        record = imports.activate_rule(prompt_user("Staging ID: "))
    except (ImportValidationError, StagingRecordNotFoundError, PermissionError) as error:
        print(error)
        return
    print(
        f"Staging ID {record.staging_id} activated as rule "
        f"{record.activated_rule_id}."
    )


def list_active_rules(imports: ImportService) -> None:
    _run(lambda: _print_active_rules(imports.list_active_rules()))


def _print_counts(
    counts: MedicationImportCounts | InteractionImportCounts | RuleValidationCounts,
) -> None:
    summary = ", ".join(f"{name}={value}" for name, value in asdict(counts).items())
    print(f"Import result: {summary}")


def _print_mapping_rows(rows: list[MedicationStagingRecord]) -> None:
    if not rows:
        print("No unresolved or ambiguous mappings.")
        return
    for row in rows:
        print(
            f"[{row.staging_id}] {row.product_name} | "
            f"{row.mapping_status} | {row.validation_message or ''}"
        )
        if row.candidate_ingredients:
            print(f"  candidates: {row.candidate_ingredients}")


def _print_staged_rules(rows: list[InteractionStagingRecord]) -> None:
    if not rows:
        print("No records.")
        return
    for row in rows:
        print(
            f"[{row.staging_id}] {row.ingredient_a_name} + "
            f"{row.ingredient_b_name} | {row.relation} | "
            f"{row.validation_status} | {row.review_status}"
        )


def _print_active_rules(rows: list[ActivatedRuleSummary]) -> None:
    if not rows:
        print("No records.")
        return
    for row in rows:
        print(
            f"[rule {row.rule_id}] {row.ingredient_a_id}+"
            f"{row.ingredient_b_id} | {row.relation} | "
            f"{row.source_name}"
        )


def _run(action) -> None:
    try:
        action()
    except (
        ImportValidationError,
        StagingRecordNotFoundError,
        ExternalSourceError,
        PermissionError,
    ) as error:
        print(error)
