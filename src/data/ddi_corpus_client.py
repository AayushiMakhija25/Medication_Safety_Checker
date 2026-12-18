"""DDI Corpus client (OpenMed/DDI-Corpus-Processed on Hugging Face)."""

from __future__ import annotations

import requests

from src.data.sources import DDI_CORPUS_DATASET, DDI_CORPUS_ROWS_URL


class DDICorpusClient:
    """Loads a small sample for demonstration — not a clinical rule database."""

    def __init__(
        self,
        dataset: str = DDI_CORPUS_DATASET,
        rows_url: str = DDI_CORPUS_ROWS_URL,
        timeout: int = 30,
    ):
        self.dataset = dataset
        self.rows_url = rows_url
        self.timeout = timeout
        self.session = requests.Session()

    def fetch_rows(
        self,
        *,
        split: str = "train",
        offset: int = 0,
        length: int = 40,
        exclude_none: bool = True,
    ) -> list[dict]:
        response = self.session.get(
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
        response.raise_for_status()
        rows = []
        for item in response.json().get("rows") or []:
            row = item.get("row") or {}
            relation = (row.get("relation") or "").upper()
            if exclude_none and relation == "NONE":
                continue
            rows.append(
                {
                    "sentence": row.get("sentence"),
                    "drug1": row.get("drug1"),
                    "drug2": row.get("drug2"),
                    "relation": relation,
                    "source_file": row.get("source_file"),
                    "sentence_id": row.get("sentence_id"),
                    "pair_id": row.get("pair_id"),
                }
            )
        return rows
