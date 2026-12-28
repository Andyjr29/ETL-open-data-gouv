"""Catalogue data.gouv.fr : jeux de données et ressources, en incrémental."""

import logging
import tempfile
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import dlt
import duckdb
import pyarrow as pa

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
        # Colonnes créées même si l'API ne les renseigne sur aucune ligne.
        columns={name: {"data_type": "text"} for name in ("title", "organization", "license")},
    )()


@dlt.source(name="datagouv")
def datagouv_source(themes: Sequence[str] = THEMES, max_pages: int = 2):
    return [_theme_resource(theme, max_pages) for theme in themes]


DVF_URL = "https://files.data.gouv.fr/geo-dvf/latest/csv/{year}/departements/{dep}.csv.gz"
# DVF ne couvre ni l'Alsace-Moselle (57, 67, 68) ni Mayotte (976).
DVF_DEPARTEMENTS = ("33", "44", "59", "69", "75")
DVF_YEAR = 2025


@dlt.resource(name="dvf_mutations", write_disposition="merge", merge_key="lot")
def dvf_mutations(departements: Sequence[str] = DVF_DEPARTEMENTS, year: int = DVF_YEAR):
    """Recharger un lot (année, département) remplace ses lignes : pas de doublons."""
    for dep in departements:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"{dep}.csv.gz"
            common.download(DVF_URL.format(year=year, dep=dep), path)
            with duckdb.connect() as con:
                # all_varchar préserve les codes INSEE (zéros en tête, Corse).
                reader = con.sql(
                    """
                    SELECT
                        ? AS lot,
                        id_mutation,
                        CAST(date_mutation AS DATE) AS date_mutation,
                        numero_disposition,
                        nature_mutation,
                        CAST(valeur_fonciere AS DOUBLE) AS valeur_fonciere,
                        code_commune,
                        code_departement,
                        id_parcelle,
                        type_local,
                        CAST(surface_reelle_bati AS DOUBLE) AS surface_reelle_bati,
                        nombre_pieces_principales
                    FROM read_csv(
                        ?, header = true, all_varchar = true,
                        delim = ',', quote = '"', escape = '"'
                    )
                    """,
                    params=[f"{year}-{dep}", str(path)],
                ).to_arrow_reader(50_000)
                for batch in reader:
                    yield pa.Table.from_batches([batch])


@dlt.source(name="dvf")
def dvf_source(departements: Sequence[str] = DVF_DEPARTEMENTS, year: int = DVF_YEAR):
    return dvf_mutations(departements, year)
