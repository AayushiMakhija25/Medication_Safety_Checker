"""Tested dosage-unit aliases and conversions. No inferred conversions."""

from __future__ import annotations

from typing import Optional

from src.exceptions import ValidationError

SIGNIFICANT_DIGITS = 12

UNIT_ALIASES = {
    "mg": "mg",
    "mcg": "mcg",
    "g": "g",
    "ml": "ml",
    "units": "units",
    "tablet": "tablet",
    "tablets": "tablet",
    "capsule": "capsule",
    "capsules": "capsule",
    "puff": "puff",
    "puffs": "puff",
}

# Multiply a value in the source unit by the factor to obtain the target unit.
CONVERSION_FACTORS: dict[tuple[str, str], float] = {
    ("mcg", "mg"): 0.001,
    ("mg", "mcg"): 1000.0,
    ("mg", "g"): 0.001,
    ("g", "mg"): 1000.0,
    ("mcg", "g"): 0.000001,
    ("g", "mcg"): 1_000_000.0,
}


def normalize_unit(unit: Optional[str]) -> Optional[str]:
    if unit is None:
        return None
    cleaned = unit.strip().lower()
    if not cleaned:
        return None
    return UNIT_ALIASES.get(cleaned, cleaned)


def units_are_compatible(entered_unit: str, rule_unit: str) -> bool:
    source = normalize_unit(entered_unit)
    target = normalize_unit(rule_unit)
    if source is None or target is None:
        return False
    if source == target:
        return True
    return (source, target) in CONVERSION_FACTORS


def convert_dose(value: float, entered_unit: str, rule_unit: str) -> float:
    source = normalize_unit(entered_unit)
    target = normalize_unit(rule_unit)
    if source is None or target is None:
        raise ValidationError("Both units are required for conversion.")
    if source == target:
        return value
    factor = CONVERSION_FACTORS.get((source, target))
    if factor is None:
        raise ValidationError(
            f"No tested conversion from '{entered_unit}' to '{rule_unit}'."
        )
    return float(f"{value * factor:.{SIGNIFICANT_DIGITS}g}")
