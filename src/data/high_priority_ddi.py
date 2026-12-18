"""
Literature-derived high-priority DDI seed pairs.

Source: Phansalkar et al., "High-priority drug–drug interactions for use in
electronic health records," JAMIA 2012 (PMC3422823).

This is a limited expert-panel list for EHR decision-support design — not a
complete clinical interaction database. Representative drug members are used
for demonstration seeding.
"""

from src.data.sources import PHANSALKAR_SOURCE_URL

HIGH_PRIORITY_DDI_PAIRS = [
    {
        "drug_a": "methylphenidate",
        "drug_b": "phenelzine",
        "relation": "CONTRAINDICATED",
        "description": "Amphetamine derivatives with MAO inhibitors.",
        "object_class": "Amphetamine derivatives",
        "precipitant_class": "MAO inhibitors",
    },
    {
        "drug_a": "atazanavir",
        "drug_b": "omeprazole",
        "relation": "CONTRAINDICATED",
        "description": "Atazanavir with proton pump inhibitors.",
        "object_class": "Atazanavir",
        "precipitant_class": "Proton pump inhibitors",
    },
    {
        "drug_a": "febuxostat",
        "drug_b": "azathioprine",
        "relation": "CONTRAINDICATED",
        "description": "Febuxostat with azathioprine/mercaptopurine.",
        "object_class": "Febuxostat",
        "precipitant_class": "Azathioprine and mercaptopurine",
    },
    {
        "drug_a": "fluoxetine",
        "drug_b": "tranylcypromine",
        "relation": "CONTRAINDICATED",
        "description": "SSRIs/serotonergic agents with MAO inhibitors.",
        "object_class": "SSRIs / serotonergic agents",
        "precipitant_class": "MAO inhibitors",
    },
    {
        "drug_a": "irinotecan",
        "drug_b": "ketoconazole",
        "relation": "CONTRAINDICATED",
        "description": "Irinotecan with strong CYP3A4 inhibitors.",
        "object_class": "Irinotecan",
        "precipitant_class": "Strong CYP3A4 inhibitors",
    },
    {
        "drug_a": "meperidine",
        "drug_b": "phenelzine",
        "relation": "CONTRAINDICATED",
        "description": "Narcotic analgesics with MAO inhibitors.",
        "object_class": "Narcotic analgesics",
        "precipitant_class": "MAO inhibitors",
    },
    {
        "drug_a": "amitriptyline",
        "drug_b": "isocarboxazid",
        "relation": "CONTRAINDICATED",
        "description": "Tricyclic antidepressants with MAO inhibitors.",
        "object_class": "Tricyclic antidepressants",
        "precipitant_class": "MAO inhibitors",
    },
    {
        "drug_a": "simvastatin",
        "drug_b": "clarithromycin",
        "relation": "CONTRAINDICATED",
        "description": "Simvastatin/lovastatin with CYP3A4 inhibitors.",
        "object_class": "Simvastatin / lovastatin",
        "precipitant_class": "CYP3A4 inhibitors",
    },
    {
        "drug_a": "ergotamine",
        "drug_b": "ketoconazole",
        "relation": "CONTRAINDICATED",
        "description": "Ergot alkaloids with CYP3A4 inhibitors.",
        "object_class": "Ergot alkaloids",
        "precipitant_class": "CYP3A4 inhibitors",
    },
    {
        "drug_a": "tizanidine",
        "drug_b": "ciprofloxacin",
        "relation": "CONTRAINDICATED",
        "description": "Tizanidine with CYP1A2 inhibitors.",
        "object_class": "Tizanidine",
        "precipitant_class": "CYP1A2 inhibitors",
    },
    {
        "drug_a": "sumatriptan",
        "drug_b": "phenelzine",
        "relation": "CONTRAINDICATED",
        "description": "Triptans with MAO inhibitors.",
        "object_class": "Triptans",
        "precipitant_class": "MAO inhibitors",
    },
    {
        "drug_a": "ramelteon",
        "drug_b": "fluvoxamine",
        "relation": "CONTRAINDICATED",
        "description": "Ramelteon with CYP1A2 inhibitors.",
        "object_class": "Ramelteon",
        "precipitant_class": "CYP1A2 inhibitors",
    },
    {
        "drug_a": "ritonavir",
        "drug_b": "carbamazepine",
        "relation": "CONTRAINDICATED",
        "description": "Protease inhibitors with strong CYP3A4 inducers.",
        "object_class": "Protease inhibitors",
        "precipitant_class": "Strong CYP3A4 inducers",
    },
    {
        "drug_a": "tranylcypromine",
        "drug_b": "procarbazine",
        "relation": "CONTRAINDICATED",
        "description": "Tranylcypromine with procarbazine.",
        "object_class": "Tranylcypromine",
        "precipitant_class": "Procarbazine",
    },
    {
        "drug_a": "amiodarone",
        "drug_b": "sotalol",
        "relation": "CONTRAINDICATED",
        "description": "QT-prolonging agents with other QT-prolonging agents.",
        "object_class": "QT-prolonging agents",
        "precipitant_class": "QT-prolonging agents",
    },
]


def as_interaction_records():
    records = []
    for pair in HIGH_PRIORITY_DDI_PAIRS:
        records.append(
            {
                **pair,
                "severity_if_sourced": "high",
                "source_name": "Phansalkar et al. 2012 high-priority DDI panel",
                "source_url": PHANSALKAR_SOURCE_URL,
                "source_record_id": (
                    f"{pair['object_class']}::{pair['precipitant_class']}"
                ),
                "version": "2012-panel-15",
                "review_status": "literature_seed",
            }
        )
    return records
