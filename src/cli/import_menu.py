"""Console actions for reference import, mapping review, and rule activation."""

from __future__ import annotations

from dataclasses import asdict

from src.cli.prompts import MenuOption, prompt_optional, prompt_user, run_menu
from src.data.sources import DATASET_VERSION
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
    options = [
        MenuOption(
            "Import sample medication references",
            lambda: _print_counts(imports.import_sample_medication_references()),
        ),
        MenuOption(
            "Import a medication reference record",
            lambda: import_medication_record(imports),
        ),
        MenuOption(
            "List unresolved or ambiguous mappings",
            lambda: _print_mapping_rows(imports.list_unresolved_mappings()),
        ),
        MenuOption("Approve a mapping", lambda: approve_mapping(imports)),
        MenuOption(
            "Leave a mapping unresolved", lambda: leave_mapping_unresolved(imports)
        ),
        MenuOption(
            "Import high-priority interaction subset",
            lambda: _print_counts(imports.import_high_priority_subset()),
        ),
        MenuOption(
            "Import DDI corpus demo subset",
            lambda: _print_counts(imports.import_ddi_corpus_subset()),
        ),
        MenuOption(
            "Validate staged interaction rules",
            lambda: _print_counts(imports.validate_staged_rules()),
        ),
        MenuOption(
            "List staged interaction rules",
            lambda: _print_staged_rules(imports.list_staged_rules()),
        ),
        MenuOption("Review a staged rule", lambda: review_staged_rule(imports)),
        MenuOption("Activate a reviewed rule", lambda: activate_rule(imports)),
        MenuOption(
            "List activated rules",
            lambda: _print_active_rules(imports.list_active_rules()),
        ),
    ]
    run_menu(options, "Back", lambda: print("\n========== REFERENCE IMPORT =========="))


def import_medication_record(imports: ImportService) -> None:
    record = {
        "product_name": prompt_user("Product name: "),
        "generic_name": prompt_optional("Generic name (optional): "),
        "ingredient_name": prompt_optional("Ingredient name (optional): "),
        "rxcui": prompt_optional("RxCUI (optional): "),
        "source_name": prompt_user("Source name: "),
        "source_record_id": prompt_optional("Source record ID (optional): "),
        "dataset_version": prompt_user(f"Dataset version [{DATASET_VERSION}]: ")
        or DATASET_VERSION,
    }
    _print_counts(imports.import_medication_references([record]))


def approve_mapping(imports: ImportService) -> None:
    approved = imports.approve_mapping(
        prompt_user("Staging ID: "),
        ingredient_name=prompt_user("Approved ingredient name: "),
        rxcui=prompt_optional("RxCUI (optional): "),
    )
    print(f"Mapping approved for {approved.product_name} -> {approved.ingredient_name}")


def leave_mapping_unresolved(imports: ImportService) -> None:
    record = imports.leave_mapping_unresolved(prompt_user("Staging ID: "))
    print(f"Staging ID {record.staging_id} left unresolved.")


def review_staged_rule(imports: ImportService) -> None:
    record = imports.review_staged_rule(prompt_user("Staging ID: "))
    print(f"Staging ID {record.staging_id} marked reviewed.")


def activate_rule(imports: ImportService) -> None:
    record = imports.activate_rule(prompt_user("Staging ID: "))
    print(
        f"Staging ID {record.staging_id} activated as rule "
        f"{record.activated_rule_id}."
    )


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
            names = ", ".join(
                f"{item.name} ({item.rxcui or 'no RxCUI'})"
                for item in row.candidate_ingredients
            )
            print(f"  candidates: {names}")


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
            f"[rule {row.rule_id}] {row.ingredient_a_name} + "
            f"{row.ingredient_b_name} | {row.relation} | "
            f"{row.source_name}"
        )
