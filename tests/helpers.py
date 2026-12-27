"""Shared test doubles for medication mapping and dataset clients."""

from __future__ import annotations

from src.data.models import CorpusInteraction, IngredientIdentity


class FakeRxNorm:
    def __init__(
        self, candidates: dict[str, list[IngredientIdentity]] | None = None
    ):
        self.candidates = {
            name.lower(): values for name, values in (candidates or {}).items()
        }

    def resolve_ingredient_candidates(self, name: str) -> list[IngredientIdentity]:
        return list(self.candidates.get(name.lower(), []))

    def resolve_ingredient(self, name: str) -> IngredientIdentity:
        matches = self.resolve_ingredient_candidates(name)
        if len(matches) == 1:
            return matches[0]
        return IngredientIdentity(name=name, rxcui=None)

    def search_drugs(self, name: str, limit: int = 3) -> list:
        return []


class FakeDDICorpus:
    def fetch_interaction_rows(self, **_kwargs) -> list[CorpusInteraction]:
        return [
            CorpusInteraction(
                sentence="Warfarin interacts with aspirin.",
                drug1="warfarin",
                drug2="aspirin",
                relation="EFFECT",
                source_file="demo.xml",
                sentence_id="s1",
                pair_id="pair-1",
            )
        ]


class FakeOpenFDA:
    def lookup_label(self, drug_name: str) -> dict | None:
        return None

    def extract_dosage_summary(self, label: dict):
        return None


def identities(**pairs: tuple[str, str]) -> dict[str, list[IngredientIdentity]]:
    return {
        product: [IngredientIdentity(name=name, rxcui=rxcui)]
        for product, (name, rxcui) in pairs.items()
    }
