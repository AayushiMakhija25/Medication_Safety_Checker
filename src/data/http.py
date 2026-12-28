"""Shared HTTP helper for third-party dataset APIs."""

from __future__ import annotations

import requests

from src.exceptions import ExternalSourceError

DEFAULT_TIMEOUT_SECONDS = 20
JSON_ACCEPT_HEADER = {"Accept": "application/json"}
NOT_FOUND_STATUS = 404


def get_json(
    session: requests.Session,
    url: str,
    *,
    params: dict | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict:
    response = _get(session, url, params=params, timeout=timeout)
    return _parse_json(response, url)


def get_optional_json(
    session: requests.Session,
    url: str,
    *,
    params: dict | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict | None:
    response = _get(session, url, params=params, timeout=timeout)
    if response.status_code == NOT_FOUND_STATUS:
        return None
    return _parse_json(response, url)


def _get(
    session: requests.Session,
    url: str,
    *,
    params: dict | None,
    timeout: int,
) -> requests.Response:
    try:
        return session.get(url, params=params, timeout=timeout)
    except requests.RequestException as error:
        raise ExternalSourceError(f"Request failed for {url}") from error


def _parse_json(response: requests.Response, url: str) -> dict:
    try:
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as error:
        raise ExternalSourceError(f"Invalid response from {url}") from error
    if not isinstance(payload, dict):
        raise ExternalSourceError(f"Invalid response from {url}")
    return payload
