"""Utilitaires partagés par les sources."""

import json
from collections.abc import Iterator
from typing import Any

from dlt.sources.helpers import requests

TIMEOUT = 120


def get_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """GET JSON. Le client dlt réessaie sur 429 et 5xx avec backoff."""
    response = requests.get(url, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def iter_jsonl(url: str, params: dict[str, Any] | None = None) -> Iterator[dict[str, Any]]:
    """Lit un export JSON Lines en streaming."""
    response = requests.get(url, params=params, timeout=TIMEOUT, stream=True)
    response.raise_for_status()
    for line in response.iter_lines():
        if line:
            yield json.loads(line)


def first(value: Any) -> Any:
    """Opendatasoft renvoie parfois un code ou un nom dans une liste."""
    if isinstance(value, list):
        return value[0] if value else None
    return value
