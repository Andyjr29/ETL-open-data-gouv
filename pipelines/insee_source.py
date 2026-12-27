"""INSEE Melodi : populations municipales de référence (accès sans clé)."""

from collections.abc import Iterator
from typing import Any

import dlt

from pipelines import common

URL = "https://api.insee.fr/melodi/data/DS_POPULATIONS_REFERENCE"
MAX_RESULT = 100_000


def parse_observation(obs: dict[str, Any]) -> dict[str, Any]:
    """`GEO` vaut par exemple '2025-COM-44109' (millésime, niveau, code)."""
    dims = obs["dimensions"]
    millesime, niveau, code = dims["GEO"].split("-", 2)
    measure = next(iter(obs["measures"].values()))
    return {
        "geo_millesime": int(millesime),
        "geo_niveau": niveau,
        "code_geo": code,
        "annee": int(dims["TIME_PERIOD"]),
        "mesure": dims["POPREF_MEASURE"],
        "valeur": measure.get("value"),
    }


@dlt.resource(
    name="populations",
    write_disposition="replace",
    columns={"valeur": {"data_type": "double"}},
)
def populations() -> Iterator[list[dict[str, Any]]]:
    # Seule PMUN est utilisée : le filtre permet de tout recevoir en une réponse.
    payload = common.get_json(
        URL, {"POPREF_MEASURE": "PMUN", "maxResult": MAX_RESULT, "totalCount": "true"}
    )
    observations = payload["observations"]
    total = payload["paging"]["count"]
    if len(observations) != total:
        raise RuntimeError(f"Melodi : réponse incomplète ({len(observations)}/{total})")
    yield [
        parse_observation(o)
        for o in observations
        if o["dimensions"]["GEO"].split("-")[1] in ("COM", "DEP")
    ]


@dlt.source(name="insee")
def insee_source():
    return populations
