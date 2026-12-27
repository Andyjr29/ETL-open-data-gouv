"""Opendatasoft Explore v2.1 : référentiel géographique (COG)."""

from collections.abc import Iterator
from typing import Any

import dlt

from pipelines import common

BASE_URL = "https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets"


def _export(dataset: str) -> Iterator[dict[str, Any]]:
    # /exports n'a pas la limite de 10 000 lignes de /records.
    yield from common.iter_jsonl(f"{BASE_URL}/{dataset}/exports/jsonl")


def _row(record: dict[str, Any], fields: tuple[str, ...]) -> dict[str, Any]:
    return {field: common.first(record.get(field)) for field in fields}


@dlt.resource(name="ref_communes", write_disposition="replace")
def ref_communes() -> Iterator[dict[str, Any]]:
    for record in _export("georef-france-commune"):
        yield _row(record, ("com_code", "com_name", "dep_code", "reg_code", "year"))


@dlt.resource(name="ref_departements", write_disposition="replace")
def ref_departements() -> Iterator[dict[str, Any]]:
    for record in _export("georef-france-departement"):
        yield _row(record, ("dep_code", "dep_name", "reg_code", "reg_name", "year"))


@dlt.source(name="ods")
def ods_source():
    return ref_communes, ref_departements
