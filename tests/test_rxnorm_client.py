from src.data.rxnorm_client import RxNormClient


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception("http error")

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.headers = {}

    def get(self, url, params=None, timeout=None):
        return FakeResponse(self.payload)


def test_find_rxcui_returns_first_identifier():
    session = FakeSession({"idGroup": {"rxnormId": ["703"]}})
    client = RxNormClient(session=session)

    assert client.find_rxcui("amiodarone") == "703"


def test_find_rxcui_returns_none_when_unmatched():
    session = FakeSession({"idGroup": {}})
    client = RxNormClient(session=session)

    assert client.find_rxcui("unknown-drug") is None
