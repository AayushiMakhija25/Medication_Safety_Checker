"""
Literature-derived high-priority DDI seed pairs.

Source: Phansalkar et al., "High-priority drug–drug interactions for use in
electronic health records," JAMIA 2012 (PMC3422823).

This is a limited expert-panel list, not a complete clinical interaction
database. Representative drug members are used for demonstration seeding.
"""

from dataclasses import dataclass

from src.data.models import InteractionRecord
from src.data.sources import PHANSALKAR_SOURCE_URL

HIGH_PRIORITY_SOURCE_NAME = "Phansalkar et al. 2012 high-priority DDI panel"
HIGH_PRIORITY_VERSION = "2012-panel-15"
HIGH_PRIORITY_REVIEW_STATUS = "literature_seed"
HIGH_PRIORITY_SEVERITY = "high"
CONTRAINDICATED = "CONTRAINDICATED"


@dataclass(frozen=True)
class HighPriorityPair:
    drug_a: str
    drug_b: str
    description: str
    object_class: str
    precipitant_class: str

    def to_interaction_record(self) -> InteractionRecord:
        return InteractionRecord(
            drug_a=self.drug_a,
            drug_b=self.drug_b,
            relation=CONTRAINDICATED,
            description=self.description,
            severity_if_sourced=HIGH_PRIORITY_SEVERITY,
            source_name=HIGH_PRIORITY_SOURCE_NAME,
            source_url=PHANSALKAR_SOURCE_URL,
            source_record_id=f"{self.object_class}::{self.precipitant_class}",
            version=HIGH_PRIORITY_VERSION,
            review_status=HIGH_PRIORITY_REVIEW_STATUS,
        )


HIGH_PRIORITY_DDI_PAIRS = [
    HighPriorityPair(
        "methylphenidate",
        "phenelzine",
        "Amphetamine derivatives with MAO inhibitors.",
        "Amphetamine derivatives",
        "MAO inhibitors",
    ),
    HighPriorityPair(
        "atazanavir",
        "omeprazole",
        "Atazanavir with proton pump inhibitors.",
        "Atazanavir",
        "Proton pump inhibitors",
    ),
    HighPriorityPair(
        "febuxostat",
        "azathioprine",
        "Febuxostat with azathioprine/mercaptopurine.",
        "Febuxostat",
        "Azathioprine and mercaptopurine",
    ),
    HighPriorityPair(
        "fluoxetine",
        "tranylcypromine",
        "SSRIs/serotonergic agents with MAO inhibitors.",
        "SSRIs / serotonergic agents",
        "MAO inhibitors",
    ),
    HighPriorityPair(
        "irinotecan",
        "ketoconazole",
        "Irinotecan with strong CYP3A4 inhibitors.",
        "Irinotecan",
        "Strong CYP3A4 inhibitors",
    ),
    HighPriorityPair(
        "meperidine",
        "phenelzine",
        "Narcotic analgesics with MAO inhibitors.",
        "Narcotic analgesics",
        "MAO inhibitors",
    ),
    HighPriorityPair(
        "amitriptyline",
        "isocarboxazid",
        "Tricyclic antidepressants with MAO inhibitors.",
        "Tricyclic antidepressants",
        "MAO inhibitors",
    ),
    HighPriorityPair(
        "simvastatin",
        "clarithromycin",
        "Simvastatin/lovastatin with CYP3A4 inhibitors.",
        "Simvastatin / lovastatin",
        "CYP3A4 inhibitors",
    ),
    HighPriorityPair(
        "ergotamine",
        "ketoconazole",
        "Ergot alkaloids with CYP3A4 inhibitors.",
        "Ergot alkaloids",
        "CYP3A4 inhibitors",
    ),
    HighPriorityPair(
        "tizanidine",
        "ciprofloxacin",
        "Tizanidine with CYP1A2 inhibitors.",
        "Tizanidine",
        "CYP1A2 inhibitors",
    ),
    HighPriorityPair(
        "sumatriptan",
        "phenelzine",
        "Triptans with MAO inhibitors.",
        "Triptans",
        "MAO inhibitors",
    ),
    HighPriorityPair(
        "ramelteon",
        "fluvoxamine",
        "Ramelteon with CYP1A2 inhibitors.",
        "Ramelteon",
        "CYP1A2 inhibitors",
    ),
    HighPriorityPair(
        "ritonavir",
        "carbamazepine",
        "Protease inhibitors with strong CYP3A4 inducers.",
        "Protease inhibitors",
        "Strong CYP3A4 inducers",
    ),
    HighPriorityPair(
        "tranylcypromine",
        "procarbazine",
        "Tranylcypromine with procarbazine.",
        "Tranylcypromine",
        "Procarbazine",
    ),
    HighPriorityPair(
        "amiodarone",
        "sotalol",
        "QT-prolonging agents with other QT-prolonging agents.",
        "QT-prolonging agents",
        "QT-prolonging agents",
    ),
]


def as_interaction_records() -> list[InteractionRecord]:
    return [pair.to_interaction_record() for pair in HIGH_PRIORITY_DDI_PAIRS]
