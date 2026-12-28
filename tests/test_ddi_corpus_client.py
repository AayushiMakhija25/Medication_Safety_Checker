from src.data.ddi_corpus_client import DDICorpusClient, to_interaction_record

from tests.helpers import FakeSession


def _client(*rows):
    payload = {"rows": [{"row": row} for row in rows]}
    return DDICorpusClient(session=FakeSession(payload))


def test_fetch_interaction_rows_skips_non_interactions():
    client = _client(
        {"drug1": "warfarin", "drug2": "aspirin", "relation": "effect"},
        {"drug1": "a", "drug2": "b", "relation": "NONE"},
    )

    rows = client.fetch_interaction_rows()

    assert [row.relation for row in rows] == ["EFFECT"]


def test_to_interaction_record_keeps_provenance():
    row = _client(
        {"drug1": " warfarin ", "drug2": "aspirin", "relation": "EFFECT", "pair_id": "p1"}
    ).fetch_rows()[0]

    record = to_interaction_record(row)

    assert record.drug_a == "warfarin"
    assert record.source_record_id == "p1"
    assert record.severity_if_sourced is None


def test_to_interaction_record_skips_incomplete_pairs():
    row = _client({"drug1": "warfarin", "relation": "EFFECT"}).fetch_rows()[0]

    assert to_interaction_record(row) is None
