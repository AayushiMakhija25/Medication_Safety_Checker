from src.data.rxnorm_client import RxNormClient

from tests.helpers import FakeSession


def _concepts(*concepts):
    return {"conceptGroup": [{"tty": "IN", "conceptProperties": list(concepts)}]}


def test_find_rxcui_returns_first_identifier():
    session = FakeSession({"idGroup": {"rxnormId": ["703"]}})
    client = RxNormClient(session=session)

    assert client.find_rxcui("amiodarone") == "703"


def test_find_rxcui_returns_none_when_unmatched():
    session = FakeSession({"idGroup": {}})
    client = RxNormClient(session=session)

    assert client.find_rxcui("unknown-drug") is None


def test_resolve_ingredient_maps_brand_to_ingredient():
    session = FakeSession(
        routes={
            "/rxcui.json": {"idGroup": {"rxnormId": ["202421"]}},
            "/properties.json": {"properties": {"name": "Coumadin", "tty": "BN"}},
            "/related.json": {
                "relatedGroup": _concepts({"rxcui": "11289", "name": "warfarin"})
            },
        }
    )

    identity = RxNormClient(session=session).resolve_ingredient("Coumadin")

    assert identity.name == "warfarin"
    assert identity.rxcui == "11289"


def test_resolve_ingredient_does_not_guess_between_candidates():
    session = FakeSession(
        routes={
            "/rxcui.json": {"idGroup": {"rxnormId": ["1"]}},
            "/properties.json": {"properties": {"name": "Combo", "tty": "BN"}},
            "/related.json": {
                "relatedGroup": _concepts(
                    {"rxcui": "2", "name": "first"},
                    {"rxcui": "3", "name": "second"},
                )
            },
        }
    )

    identity = RxNormClient(session=session).resolve_ingredient("Combo")

    assert identity.rxcui is None


def test_search_drugs_respects_limit():
    session = FakeSession(
        {
            "drugGroup": _concepts(
                {"rxcui": "1", "name": "one"},
                {"rxcui": "2", "name": "two"},
            )
        }
    )

    drugs = RxNormClient(session=session).search_drugs("drug", limit=1)

    assert [drug.name for drug in drugs] == ["one"]
