"""DDI Corpus client for OpenMed/DDI-Corpus-Processed on Hugging Face."""

from __future__ import annotations

import requests

from src.data.http import get_json
from src.data.models import CorpusInteraction
from src.data.sources import DDI_CORPUS_DATASET, DDI_CORPUS_ROWS_URL

CORPUS_TIMEOUT_SECONDS = 30
NO_INTERACTION = "NONE"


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
        exclude_none: bool = True,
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
        ) or {}

        interactions: list[CorpusInteraction] = []
        for item in payload.get("rows") or []:
            interaction = _to_corpus_interaction(item.get("row") or {})
            if exclude_none and interaction.relation == NO_INTERACTION:
                continue
            interactions.append(interaction)
        return interactions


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
