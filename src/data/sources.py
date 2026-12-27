"""Catalog of publicly discoverable dataset sources used by this project."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DatasetSource:
    name: str
    description: str
    source_url: str
    license_note: str
    project_use: str


DATASET_SOURCES = [
    DatasetSource(
        name="RxNorm – NLM",
        description=(
            "Normalized clinical drug names, concepts, and identifiers (RxCUI). "
            "Use the current RxNorm / RxNav API for active concepts; distinguish "
            "prescribable-content release from the full RxNorm release."
        ),
        source_url="https://rxnav.nlm.nih.gov/REST/",
        license_note="RxNorm vocabulary terms of use (NLM).",
        project_use="Standardize medication names and map product concepts.",
    ),
    DatasetSource(
        name="DDI Corpus – Hugging Face (OpenMed/DDI-Corpus-Processed)",
        description=(
            "Sentence-level drug-drug interaction examples (7,142) labeled "
            "MECHANISM, EFFECT, ADVISE, INT, or NONE. SemEval-2013 DDI Corpus."
        ),
        source_url="https://huggingface.co/datasets/OpenMed/DDI-Corpus-Processed",
        license_note="CC BY-NC 4.0 — not a complete clinical rule database.",
        project_use=(
            "Educational NLP/research reference or small reviewed demonstration "
            "pair table; requires human review before clinical use."
        ),
    ),
    DatasetSource(
        name="openFDA Drug Label API",
        description=(
            "FDA-submitted structured product labels (JSON): warnings, "
            "contraindications, dosage, and drug interactions sections."
        ),
        source_url="https://api.fda.gov/drug/label.json",
        license_note=(
            "FDA open data; may not be verified or identical to current marketing. "
            "Do not rely on for medical-care decisions."
        ),
        project_use="Programmatic label lookup to support dosage/warning context.",
    ),
    DatasetSource(
        name="High-priority DDI research paper (Phansalkar et al., 2012)",
        description=(
            "Expert-panel consensus of limited high-severity interaction pairs "
            "for EHR decision support. Not an exhaustive interaction database."
        ),
        source_url="https://pmc.ncbi.nlm.nih.gov/articles/PMC3422823/",
        license_note="Literature reference; final panel list is not complete.",
        project_use="Seed high-severity demonstration rules and guide alert design.",
    ),
]

RXNORM_BASE_URL = "https://rxnav.nlm.nih.gov/REST"
OPENFDA_LABEL_URL = "https://api.fda.gov/drug/label.json"
DDI_CORPUS_DATASET = "OpenMed/DDI-Corpus-Processed"
DDI_CORPUS_ROWS_URL = "https://datasets-server.huggingface.co/rows"
DDI_CORPUS_SOURCE_NAME = "DDI Corpus – OpenMed/DDI-Corpus-Processed"
DDI_CORPUS_SOURCE_URL = "https://huggingface.co/datasets/OpenMed/DDI-Corpus-Processed"
PHANSALKAR_SOURCE_URL = "https://pmc.ncbi.nlm.nih.gov/articles/PMC3422823/"
DATASET_VERSION = "demo-v1"
