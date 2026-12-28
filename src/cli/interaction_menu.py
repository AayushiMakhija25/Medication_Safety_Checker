"""Console display for interaction screening."""

from __future__ import annotations

from src.cli.check_runner import print_check_header, print_unmapped_products
from src.models.interaction import InteractionCheckResult, InteractionFinding


def print_interaction_result(result: InteractionCheckResult) -> None:
    print_check_header(result)
    print(f"INGREDIENT PAIRS CHECKED: {len(result.pairs)}")
    print_unmapped_products(result.unmapped_products, "pair matching")

    for finding in result.findings:
        _print_finding(finding)

    for unmatched in result.unmatched_pairs:
        print("[NO INTERACTION MATCH]")
        print(f"Pair: {unmatched.pair.label}")
        print(f"Reason: {unmatched.message}")

    if not result.findings and not result.unmatched_pairs:
        print("No ingredient pairs were available for interaction checking.")

    print(result.limitation_note)


def _print_finding(finding: InteractionFinding) -> None:
    rule = finding.rule
    print("[INTERACTION MATCH]")
    print(f"Medicines: {' + '.join(finding.product_names)}")
    print(f"Ingredients: {finding.pair.label}")
    print(f"Rule ID: {rule.rule_id}")
    print(f"Relation: {rule.relation}")
    print(f"Reason: {finding.reason}")
    print(f"Source: {rule.source_name or 'not supplied'}")
    print(f"Source record: {rule.source_record_id or 'not supplied'}")
    print(f"Source URL: {rule.source_url or 'not supplied'}")
    print(f"Dataset version: {rule.version or 'not supplied'}")
    print(f"Review status: {rule.review_status or 'not supplied'}")
    print(f"Severity: {finding.severity_label}")
