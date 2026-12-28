"""Console display for dosage-rule validation."""

from __future__ import annotations

from src.cli.check_runner import print_check_header
from src.models.dosage import DosageCheckItem, DosageCheckResult


def print_dosage_result(result: DosageCheckResult) -> None:
    print_check_header(result)

    if not result.items:
        print("No active medicines to evaluate.")
    for item in result.items:
        _print_item(item)

    print(result.limitation_note)


def _print_item(item: DosageCheckItem) -> None:
    record = item.record
    print("[DOSE CHECK]")
    print(f"Product: {record.product_name}")
    print(f"Entered dose: {record.dose_value} {record.dose_unit}")
    print(f"Result: {item.status}")
    print(f"Reason: {item.message}")
    rule = item.rule
    if rule is None:
        return
    if item.converted_dose is not None:
        print(f"Compared dose: {item.converted_dose} {rule.unit}")
    print(f"Rule ID: {rule.dosage_rule_id}")
    if rule.source_url:
        print(f"Source: {rule.source_url}")
    if rule.review_date:
        print(f"Review date: {rule.review_date}")
