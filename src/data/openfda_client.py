"""openFDA Drug Label API client for structured product label lookup."""

from __future__ import annotations

import requests

from src.data.sources import OPENFDA_LABEL_URL


class OpenFDAClient:
    def __init__(self, base_url: str = OPENFDA_LABEL_URL, timeout: int = 25):
        self.base_url = base_url
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def lookup_label(self, drug_name: str) -> dict | None:
        query = f'openfda.generic_name:"{drug_name}" OR openfda.brand_name:"{drug_name}"'
        response = self.session.get(
            self.base_url,
            params={"search": query, "limit": 1},
            timeout=self.timeout,
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        results = response.json().get("results") or []
        return results[0] if results else None

    def extract_dosage_summary(self, label: dict) -> dict:
        openfda = label.get("openfda") or {}
        dosage_sections = label.get("dosage_and_administration") or []
        dosage_text = " ".join(dosage_sections)[:1000] if dosage_sections else None
        return {
            "generic_name": (openfda.get("generic_name") or [None])[0],
            "brand_name": (openfda.get("brand_name") or [None])[0],
            "route": (openfda.get("route") or [None])[0],
            "dosage_form": (openfda.get("dosage_form") or [None])[0],
            "product_ndc": (openfda.get("product_ndc") or [None])[0],
            "warnings": " ".join(label.get("warnings") or [])[:1000] or None,
            "contraindications": " ".join(label.get("contraindications") or [])[:1000]
            or None,
            "drug_interactions": " ".join(label.get("drug_interactions") or [])[:1000]
            or None,
            "dosage_text": dosage_text,
            "set_id": label.get("set_id"),
            "source_url": (
                f"https://api.fda.gov/drug/label.json?search=set_id:{label.get('set_id')}"
                if label.get("set_id")
                else OPENFDA_LABEL_URL
            ),
        }
