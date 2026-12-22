from src.data.high_priority_ddi import HIGH_PRIORITY_DDI_PAIRS, as_interaction_records


def test_high_priority_list_has_fifteen_pairs():
    assert len(HIGH_PRIORITY_DDI_PAIRS) == 15


def test_interaction_records_are_literature_seeded():
    records = as_interaction_records()

    assert records[0].review_status == "literature_seed"
    assert records[0].severity_if_sourced == "high"
    assert records[0].drug_a
    assert records[0].drug_b
