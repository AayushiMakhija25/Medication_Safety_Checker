from src.data.openfda_client import OpenFDAClient


def test_extract_dosage_summary_reads_label_fields():
    client = OpenFDAClient()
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

    summary = client.extract_dosage_summary(label)

    assert summary.generic_name == "amiodarone"
    assert summary.route == "ORAL"
    assert "set_id:abc" in summary.source_url
