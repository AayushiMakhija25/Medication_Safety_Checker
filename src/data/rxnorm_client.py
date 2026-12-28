"""RxNorm (NLM RxNav) client for medication name standardization."""

from __future__ import annotations

import requests

from src.data.http import DEFAULT_TIMEOUT_SECONDS, JSON_ACCEPT_HEADER, get_json
from src.data.models import DrugConcept, IngredientIdentity
from src.data.sources import RXNORM_BASE_URL

INGREDIENT_TERM_TYPE = "IN"
DEFAULT_SEARCH_LIMIT = 5
NORMALIZED_SEARCH = 2


class RxNormClient:
    def __init__(
        self,
        base_url: str = RXNORM_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        session: requests.Session | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update(JSON_ACCEPT_HEADER)

    def find_rxcui(self, name: str) -> str | None:
        payload = self._get("rxcui.json", {"name": name, "search": NORMALIZED_SEARCH})
        ids = payload.get("idGroup", {}).get("rxnormId") or []
        return str(ids[0]) if ids else None

    def search_drugs(
        self, name: str, limit: int = DEFAULT_SEARCH_LIMIT
    ) -> list[DrugConcept]:
        payload = self._get("drugs.json", {"name": name})
        return _to_drug_concepts(payload.get("drugGroup", {}))[:limit]

    def resolve_ingredient(self, name: str) -> IngredientIdentity:
        candidates = self.resolve_ingredient_candidates(name)
        if len(candidates) == 1:
            return candidates[0]
        fallback_name = name.strip()
        return IngredientIdentity(name=fallback_name)

    def resolve_ingredient_candidates(self, name: str) -> list[IngredientIdentity]:
        fallback_name = name.strip()
        rxcui = self.find_rxcui(fallback_name)
        if not rxcui:
            return []

        concept = self._find_concept(rxcui, fallback_name)
        if concept.term_type != INGREDIENT_TERM_TYPE:
            ingredients = self._related_ingredients(rxcui)
            if ingredients:
                return [
                    IngredientIdentity(name=ingredient.name, rxcui=ingredient.rxcui)
                    for ingredient in ingredients
                ]
        return [IngredientIdentity(name=concept.name, rxcui=rxcui)]

    def _find_concept(self, rxcui: str, fallback_name: str) -> DrugConcept:
        payload = self._get(f"rxcui/{rxcui}/properties.json")
        properties = payload.get("properties") or {}
        return DrugConcept(
            rxcui=rxcui,
            name=properties.get("name") or fallback_name,
            term_type=properties.get("tty"),
        )

    def _related_ingredients(self, rxcui: str) -> list[DrugConcept]:
        payload = self._get(
            f"rxcui/{rxcui}/related.json", {"tty": INGREDIENT_TERM_TYPE}
        )
        return _to_drug_concepts(payload.get("relatedGroup", {}))

    def _get(self, path: str, params: dict | None = None) -> dict:
        return get_json(
            self.session,
            f"{self.base_url}/{path}",
            params=params,
            timeout=self.timeout,
        )


def _to_drug_concepts(container: dict) -> list[DrugConcept]:
    return [
        _to_drug_concept(concept, group.get("tty"))
        for group in container.get("conceptGroup") or []
        for concept in group.get("conceptProperties") or []
    ]


def _to_drug_concept(concept: dict, fallback_term_type: str | None) -> DrugConcept:
    return DrugConcept(
        rxcui=str(concept.get("rxcui") or ""),
        name=str(concept.get("name") or ""),
        term_type=concept.get("tty") or fallback_term_type,
        synonym=concept.get("synonym"),
    )
