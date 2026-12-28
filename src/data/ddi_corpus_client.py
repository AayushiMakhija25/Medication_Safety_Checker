"""DDI Corpus client for OpenMed/DDI-Corpus-Processed on Hugging Face."""

from __future__ import annotations

import requests

from src.data.http import get_json
from src.data.models import CorpusInteraction, InteractionRecord
from src.data.sources import (
    DATASET_VERSION,
    DDI_CORPUS_DATASET,
    DDI_CORPUS_ROWS_URL,
    DDI_CORPUS_SOURCE_NAME,
    DDI_CORPUS_SOURCE_URL,
)

CORPUS_TIMEOUT_SECONDS = 30
NO_INTERACTION = "NONE"
CORPUS_REVIEW_STATUS = "demo_unreviewed"


class DDICorpusClient:
    def __init__(
        self,
        dataset: str = DDI_CORPUS_DATASET,
        rows_url: str = DDI_CORPUS_ROWS_URL,
        timeout: int = CORPUS_TIMEOUT_SECONDS,
        session: requests.Session | None = None,
    ):
        self.dataset = dataset
        self.rows_url = rows_url
        self.timeout = timeout
        self.session = session or requests.Session()

    def fetch_rows(
        self,
        *,
        split: str = "train",
        offset: int = 0,
        length: int = 40,
    ) -> list[CorpusInteraction]:
        payload = get_json(
            self.session,
            self.rows_url,
            params={
                "dataset": self.dataset,
                "config": "default",
                "split": split,
                "offset": offset,
                "length": length,
            },
            timeout=self.timeout,
        )
        return [
            _to_corpus_interaction(item.get("row") or {})
            for item in payload.get("rows") or []
        ]

    def fetch_interaction_rows(
        self,
        *,
        split: str = "train",
        offset: int = 0,
        length: int = 40,
    ) -> list[CorpusInteraction]:
        return [
            interaction
            for interaction in self.fetch_rows(
                split=split, offset=offset, length=length
            )
            if interaction.relation != NO_INTERACTION
        ]


def to_interaction_record(row: CorpusInteraction) -> InteractionRecord | None:
    drug_a = (row.drug1 or "").strip()
    drug_b = (row.drug2 or "").strip()
    if not drug_a or not drug_b:
        return None
    return InteractionRecord(
        drug_a=drug_a,
        drug_b=drug_b,
        relation=row.relation,
        description=row.sentence,
        severity_if_sourced=None,
        source_name=DDI_CORPUS_SOURCE_NAME,
        source_url=DDI_CORPUS_SOURCE_URL,
        source_record_id=row.pair_id,
        version=DATASET_VERSION,
        review_status=CORPUS_REVIEW_STATUS,
    )


def _to_corpus_interaction(row: dict) -> CorpusInteraction:
    return CorpusInteraction(
        sentence=row.get("sentence"),
        drug1=row.get("drug1"),
        drug2=row.get("drug2"),
        relation=(row.get("relation") or "").upper(),
        source_file=row.get("source_file"),
        sentence_id=row.get("sentence_id"),
        pair_id=row.get("pair_id"),
    )
