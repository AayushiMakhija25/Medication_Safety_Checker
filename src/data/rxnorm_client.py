"""RxNorm (NLM RxNav) client for medication name standardization."""

from __future__ import annotations

import requests

from src.data.sources import RXNORM_BASE_URL


class RxNormClient:
    def __init__(self, base_url: str = RXNORM_BASE_URL, timeout: int = 20):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def find_rxcui(self, name: str) -> str | None:
        response = self.session.get(
            f"{self.base_url}/rxcui.json",
            params={"name": name, "search": 2},
            timeout=self.timeout,
        )
        response.raise_for_status()
        ids = response.json().get("idGroup", {}).get("rxnormId") or []
        return str(ids[0]) if ids else None

    def get_properties(self, rxcui: str) -> dict | None:
        response = self.session.get(
            f"{self.base_url}/rxcui/{rxcui}/properties.json",
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json().get("properties")

    def get_related(self, rxcui: str, term_types: str = "IN") -> list[dict]:
        response = self.session.get(
            f"{self.base_url}/rxcui/{rxcui}/related.json",
            params={"tty": term_types},
            timeout=self.timeout,
        )
        response.raise_for_status()
        concepts: list[dict] = []
        for group in response.json().get("relatedGroup", {}).get("conceptGroup", []) or []:
            concepts.extend(group.get("conceptProperties") or [])
        return concepts

    def search_drugs(self, name: str, limit: int = 5) -> list[dict]:
        response = self.session.get(
            f"{self.base_url}/drugs.json",
            params={"name": name},
            timeout=self.timeout,
        )
        response.raise_for_status()
        results: list[dict] = []
        for group in response.json().get("drugGroup", {}).get("conceptGroup", []) or []:
            for concept in group.get("conceptProperties") or []:
                results.append(
                    {
                        "rxcui": concept.get("rxcui"),
                        "name": concept.get("name"),
                        "tty": concept.get("tty") or group.get("tty"),
                        "synonym": concept.get("synonym"),
                    }
                )
                if len(results) >= limit:
                    return results
        return results

    def resolve_ingredient(self, name: str) -> dict | None:
        rxcui = self.find_rxcui(name)
        if not rxcui:
            return {"name": name.strip(), "rxcui": None}

        properties = self.get_properties(rxcui) or {}
        tty = properties.get("tty")
        if tty == "IN":
            return {
                "name": properties.get("name") or name.strip(),
                "rxcui": rxcui,
            }

        ingredients = self.get_related(rxcui, term_types="IN")
        if ingredients:
            ingredient = ingredients[0]
            return {
                "name": ingredient.get("name") or name.strip(),
                "rxcui": ingredient.get("rxcui"),
            }

        return {
            "name": properties.get("name") or name.strip(),
            "rxcui": rxcui,
        }
