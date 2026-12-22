"""Shared HTTP helper for third-party dataset APIs."""

from __future__ import annotations

import requests

from src.exceptions import ExternalSourceError

DEFAULT_TIMEOUT_SECONDS = 20
JSON_ACCEPT_HEADER = {"Accept": "application/json"}


def get_json(
    session: requests.Session,
    url: str,
    *,
    params: dict | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    allow_not_found: bool = False,
) -> dict | None:
    try:
        response = session.get(url, params=params, timeout=timeout)
    except requests.RequestException as error:
        raise ExternalSourceError(f"Request failed for {url}") from error

    if allow_not_found and response.status_code == 404:
        return None

    try:
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as error:
        raise ExternalSourceError(f"Invalid response from {url}") from error
