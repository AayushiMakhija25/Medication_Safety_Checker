"""RxNorm (NLM RxNav) client for medication name standardization."""

from __future__ import annotations

import requests

from src.data.http import DEFAULT_TIMEOUT_SECONDS, JSON_ACCEPT_HEADER, get_json
from src.data.models import DrugConcept, IngredientIdentity
from src.data.sources import RXNORM_BASE_URL

INGREDIENT_TERM_TYPE = "IN"
DEFAULT_SEARCH_LIMIT = 5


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
        payload = get_json(
            self.session,
            f"{self.base_url}/rxcui.json",
            params={"name": name, "search": 2},
            timeout=self.timeout,
        )
        ids = payload.get("idGroup", {}).get("rxnormId") or []
        return str(ids[0]) if ids else None

    def get_properties(self, rxcui: str) -> dict | None:
        payload = get_json(
            self.session,
            f"{self.base_url}/rxcui/{rxcui}/properties.json",
            timeout=self.timeout,
        )
        return payload.get("properties")

    def get_related(
        self, rxcui: str, term_types: str = INGREDIENT_TERM_TYPE
    ) -> list[DrugConcept]:
        payload = get_json(
            self.session,
            f"{self.base_url}/rxcui/{rxcui}/related.json",
            params={"tty": term_types},
            timeout=self.timeout,
        )
        concepts: list[DrugConcept] = []
        for group in payload.get("relatedGroup", {}).get("conceptGroup", []) or []:
            for concept in group.get("conceptProperties") or []:
                concepts.append(_to_drug_concept(concept, group.get("tty")))
        return concepts

    def search_drugs(
        self, name: str, limit: int = DEFAULT_SEARCH_LIMIT
    ) -> list[DrugConcept]:
        payload = get_json(
            self.session,
            f"{self.base_url}/drugs.json",
            params={"name": name},
            timeout=self.timeout,
        )
        results: list[DrugConcept] = []
        for group in payload.get("drugGroup", {}).get("conceptGroup", []) or []:
            for concept in group.get("conceptProperties") or []:
                results.append(_to_drug_concept(concept, group.get("tty")))
                if len(results) >= limit:
                    return results
        return results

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

        properties = self.get_properties(rxcui) or {}
        if properties.get("tty") == INGREDIENT_TERM_TYPE:
            return [
                IngredientIdentity(
                    name=properties.get("name") or fallback_name,
                    rxcui=rxcui,
                )
            ]

        related_ingredients = self.get_related(rxcui)
        if related_ingredients:
            return [
                IngredientIdentity(name=ingredient.name, rxcui=ingredient.rxcui)
                for ingredient in related_ingredients
            ]

        return [
            IngredientIdentity(
                name=properties.get("name") or fallback_name,
                rxcui=rxcui,
            )
        ]


def _to_drug_concept(concept: dict, fallback_term_type: str | None) -> DrugConcept:
    return DrugConcept(
        rxcui=str(concept.get("rxcui") or ""),
        name=str(concept.get("name") or ""),
        term_type=concept.get("tty") or fallback_term_type,
        synonym=concept.get("synonym"),
    )
