"""openFDA Drug Label API client for structured product label lookup."""

from __future__ import annotations

import requests

from src.data.http import JSON_ACCEPT_HEADER, get_json
from src.data.models import LabelSummary
from src.data.sources import OPENFDA_LABEL_URL

LABEL_TIMEOUT_SECONDS = 25
TEXT_LIMIT = 1000


class OpenFDAClient:
    def __init__(
        self,
        base_url: str = OPENFDA_LABEL_URL,
        timeout: int = LABEL_TIMEOUT_SECONDS,
        session: requests.Session | None = None,
    ):
        self.base_url = base_url
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update(JSON_ACCEPT_HEADER)

    def lookup_label(self, drug_name: str) -> dict | None:
        query = f'openfda.generic_name:"{drug_name}" OR openfda.brand_name:"{drug_name}"'
        payload = get_json(
            self.session,
            self.base_url,
            params={"search": query, "limit": 1},
            timeout=self.timeout,
            allow_not_found=True,
        )
        if payload is None:
            return None
        results = payload.get("results") or []
        return results[0] if results else None

    def extract_dosage_summary(self, label: dict) -> LabelSummary:
        openfda_fields = label.get("openfda") or {}
        return LabelSummary(
            generic_name=_first(openfda_fields.get("generic_name")),
            brand_name=_first(openfda_fields.get("brand_name")),
            route=_first(openfda_fields.get("route")),
            dosage_form=_first(openfda_fields.get("dosage_form")),
            product_ndc=_first(openfda_fields.get("product_ndc")),
            warnings=_joined(label.get("warnings")),
            contraindications=_joined(label.get("contraindications")),
            drug_interactions=_joined(label.get("drug_interactions")),
            dosage_text=_joined(label.get("dosage_and_administration")),
            set_id=label.get("set_id"),
            source_url=_label_source_url(label.get("set_id")),
        )


def _first(values) -> str | None:
    if not values:
        return None
    return values[0]


def _joined(values) -> str | None:
    if not values:
        return None
    text = " ".join(values).strip()
    if not text:
        return None
    return text[:TEXT_LIMIT]


def _label_source_url(set_id: str | None) -> str:
    if not set_id:
        return OPENFDA_LABEL_URL
    return f"{OPENFDA_LABEL_URL}?search=set_id:{set_id}"
