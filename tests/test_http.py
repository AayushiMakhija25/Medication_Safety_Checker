import pytest
import requests

from src.data.http import get_json, get_optional_json
from src.exceptions import ExternalSourceError

from tests.helpers import FakeSession

URL = "https://example.test/data"


class UnreachableSession:
    def get(self, url, params=None, timeout=None):
        raise requests.ConnectionError("offline")


def test_get_json_translates_connection_errors():
    with pytest.raises(ExternalSourceError):
        get_json(UnreachableSession(), URL)


def test_get_json_translates_http_errors():
    with pytest.raises(ExternalSourceError):
        get_json(FakeSession({}, status_code=500), URL)


def test_get_json_rejects_unexpected_payloads():
    with pytest.raises(ExternalSourceError):
        get_json(FakeSession([]), URL)


def test_get_optional_json_returns_none_when_not_found():
    assert get_optional_json(FakeSession({}, status_code=404), URL) is None
