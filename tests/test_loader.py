from src.data.loader import DatasetSeeder
from src.exceptions import ExternalSourceError

from tests.helpers import FakeDDICorpus, FakeRxNorm


class FailingOpenFDA:
    def lookup_label(self, drug_name: str):
        raise ExternalSourceError("openFDA unavailable")


def test_failed_label_lookups_are_reported(connection):
    seeder = DatasetSeeder(
        connection,
        rxnorm=FakeRxNorm(),
        openfda=FailingOpenFDA(),
        ddi_corpus=FakeDDICorpus(),
    )

    summary = seeder.seed(ddi_sample_size=1)

    assert summary.processed_drugs > 0
    assert summary.failed_label_lookups == summary.processed_drugs
