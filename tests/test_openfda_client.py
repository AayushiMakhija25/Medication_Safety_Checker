from src.data.openfda_client import OpenFDAClient

from tests.helpers import FakeSession


def test_lookup_label_returns_summary():
    label = {
        "openfda": {
            "generic_name": ["amiodarone"],
            "brand_name": ["Pacerone"],
            "route": ["ORAL"],
            "dosage_form": ["TABLET"],
            "product_ndc": ["123"],
        },
        "dosage_and_administration": ["Take as directed."],
        "warnings": ["Warning text"],
        "set_id": "abc",
    }
    client = OpenFDAClient(session=FakeSession({"results": [label]}))

    summary = client.lookup_label("amiodarone")

    assert summary.generic_name == "amiodarone"
    assert summary.route == "ORAL"
    assert "set_id:abc" in summary.source_url


def test_lookup_label_returns_none_when_missing():
    client = OpenFDAClient(session=FakeSession({}, status_code=404))

    assert client.lookup_label("unknown") is None
