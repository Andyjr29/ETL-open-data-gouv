"""Tests hors ligne : les appels HTTP sont simulés."""

import gzip

import duckdb
import pytest

from pipelines import common, run
from quality.checks import DataQualityError, run_checks

NO_MINIMUM: dict[str, int] = {}


def _obs(geo: str, value: int) -> dict:
    return {
        "dimensions": {"GEO": geo, "TIME_PERIOD": "2023", "POPREF_MEASURE": "PMUN"},
        "measures": {"OBS_VALUE_NIVEAU": {"value": value}},
    }


def fake_get_json(url: str, params: dict | None = None) -> dict:
    if "melodi" in url:
        observations = [_obs("2025-COM-44109", 327734), _obs("2025-DEP-44", 1500000)]
        return {"observations": observations, "paging": {"count": 2}}
    theme = (params or {}).get("q", "x")
    dataset = {
        "id": theme,
        "title": theme,
        "last_update": "2026-12-01T00:00:00+00:00",
        "resources": [{"id": f"r-{theme}", "format": "csv"}],
    }
    return {"data": [dataset], "next_page": None}


def fake_iter_jsonl(url: str, params: dict | None = None):
    if "commune" in url:
        yield {
            "com_code": ["44109"],
            "com_name": ["Nantes"],
            "dep_code": ["44"],
            "reg_code": ["52"],
            "year": "2025",
        }
    else:
        yield {
            "dep_code": ["44"],
            "dep_name": ["Loire-Atlantique"],
            "reg_code": ["52"],
            "reg_name": ["Pays de la Loire"],
            "year": "2025",
        }


def fake_download(url: str, target) -> None:
    header = (
        "id_mutation,date_mutation,numero_disposition,nature_mutation,valeur_fonciere,"
        "code_commune,code_departement,id_parcelle,type_local,surface_reelle_bati,"
        "nombre_pieces_principales"
    )
    dep = target.name.split(".")[0]
    flat = f"m-{dep},2025-03-01,1,Vente,200000,44109,44,p1,Appartement,50,2"
    with gzip.open(target, "wt", encoding="utf-8") as handle:
        handle.write("\n".join([header, flat, flat]) + "\n")


@pytest.fixture
def warehouse(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "get_json", fake_get_json)
    monkeypatch.setattr(common, "iter_jsonl", fake_iter_jsonl)
    monkeypatch.setattr(common, "download", fake_download)
    db = tmp_path / "test.duckdb"
    run.run(db, NO_MINIMUM)
    return db


def test_marts_join_on_cog(warehouse):
    with duckdb.connect(str(warehouse)) as con:
        row = con.execute("SELECT nom, population_municipale FROM marts.communes").fetchone()
        dep = con.execute("SELECT population_municipale FROM marts.departements").fetchone()
    assert row == ("Nantes", 327734)
    assert dep == (1500000,)


def test_rerun_is_idempotent(warehouse):
    run.run(warehouse, NO_MINIMUM)
    with duckdb.connect(str(warehouse)) as con:
        assert con.execute("SELECT count(*) FROM raw.datasets").fetchone() == (5,)
        assert con.execute("SELECT count(*) FROM raw.datasets__resources").fetchone() == (5,)


def test_duplicates_block_publication(warehouse):
    with duckdb.connect(str(warehouse)) as con:
        con.execute("INSERT INTO raw.ref_communes SELECT * FROM raw.ref_communes")
        with pytest.raises(DataQualityError, match="doublon"):
            run_checks(con, NO_MINIMUM)


def test_volume_drop_is_detected(warehouse):
    with duckdb.connect(str(warehouse)) as con:
        con.execute("DELETE FROM raw.populations WHERE geo_niveau = 'DEP'")
        with pytest.raises(DataQualityError, match="rupture de volume"):
            run_checks(con, NO_MINIMUM)
