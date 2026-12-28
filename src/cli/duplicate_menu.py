"""Console display for duplicate ingredient screening."""

from __future__ import annotations

from src.cli.check_runner import print_check_header, print_unmapped_products
from src.models.duplicate import DuplicateCheckResult, DuplicateFinding, IngredientGroup


def print_duplicate_result(result: DuplicateCheckResult) -> None:
    print_check_header(result)

    print("Ingredient groups:")
    if not result.groups:
        print("  (none)")
    for group in result.groups:
        _print_group(group)

    print_unmapped_products(result.unmapped_products, "duplicate grouping")

    if not result.findings:
        print("No duplicate active ingredients found.")
    for finding in result.findings:
        _print_finding(finding)

    print(result.limitation_note)


def _print_group(group: IngredientGroup) -> None:
    print(
        f"  [{group.identifier}] {group.ingredient_name}: "
        f"{' + '.join(group.product_names)}"
    )


def _print_finding(finding: DuplicateFinding) -> None:
    group = finding.group
    print("[DUPLICATE INGREDIENT]")
    print(f"Products: {' + '.join(group.product_names)}")
    print(f"Ingredient ID: {group.identifier}")
    print(f"Ingredient: {group.ingredient_name}")
    print("Doses:")
    for record in group.records:
        print(f"  - {record.product_name}: {record.dose_value} {record.dose_unit}")
    print(f"Reason: {finding.reason}")
    print(f"Rule ID: {finding.rule_id}")
