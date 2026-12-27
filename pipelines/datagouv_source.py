"""Catalogue data.gouv.fr : jeux de données et ressources, en incrémental."""

import logging
from collections.abc import Iterator, Sequence
from typing import Any

import dlt

from pipelines import common

BASE_URL = "https://www.data.gouv.fr/api/1/datasets/"
THEMES = ("population", "dvf", "energie", "transport", "sirene")
INITIAL_CURSOR = "2020-01-01T00:00:00+00:00"
log = logging.getLogger(__name__)


def _flatten(item: dict[str, Any]) -> dict[str, Any]:
    """Ne garde que les champs utiles (évite l'explosion du schéma via `extras`)."""
    return {
        "id": item["id"],
        "title": item.get("title"),
        "organization": (item.get("organization") or {}).get("name"),
        "license": item.get("license"),
        "updated_at": item.get("last_update") or item.get("last_modified"),
        "resources": [
            {k: r.get(k) for k in ("id", "title", "format", "url", "filesize")}
            for r in item.get("resources") or []
        ],
    }


def _theme_resource(theme: str, max_pages: int):
    def fetch(
        updated_at=dlt.sources.incremental(
            "updated_at", initial_value=INITIAL_CURSOR, row_order="desc"
        ),
    ) -> Iterator[list[dict[str, Any]]]:
        url: str | None = BASE_URL
        params: dict[str, Any] | None = {"q": theme, "page_size": 50, "sort": "-last_update"}
        for _ in range(max_pages):
            payload = common.get_json(url, params)
            yield [_flatten(item) for item in payload["data"]]
            url, params = payload.get("next_page"), None  # l'URL contient déjà les paramètres
            if not url:
                return
        log.warning("Thème %s tronqué à %s pages", theme, max_pages)

    # Un nom par thème = un curseur incrémental par thème.
    return dlt.resource(
        fetch,
        name=f"datasets_{theme}",
        table_name="datasets",
        write_disposition="merge",
        primary_key="id",
    )()


@dlt.source(name="datagouv")
def datagouv_source(themes: Sequence[str] = THEMES, max_pages: int = 2):
    return [_theme_resource(theme, max_pages) for theme in themes]
