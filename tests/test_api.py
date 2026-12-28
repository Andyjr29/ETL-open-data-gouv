"""Tests de l'API et de la publication DVF, sur la base simulée."""

import sqlite3

import duckdb
import pytest
from fastapi.testclient import TestClient

from api.main import app
from pipelines import run
from pipelines.export_sqlite import export
from quality.checks import DataQualityError, run_checks
from tests.test_pipeline import NO_MINIMUM, warehouse  # noqa: F401


@pytest.fixture
def client(warehouse, monkeypatch):  # noqa: F811
    monkeypatch.setenv("WAREHOUSE_PATH", str(warehouse))
    return TestClient(app)


def test_commune_and_price(client):
    assert client.get("/communes/44109").json()["nom"] == "Nantes"
    assert client.get("/communes/00000").status_code == 404
    assert client.get("/communes?departement=44&limit=0").status_code == 422
    prix = client.get("/communes/44109/prix").json()
    assert prix[0]["prix_median_m2"] == 4000
    assert prix[0]["nb_ventes"] == 5  # lignes dupliquées comptées une fois


def test_dvf_reload_does_not_duplicate(warehouse):  # noqa: F811
    run.run(warehouse, NO_MINIMUM)
    with duckdb.connect(str(warehouse)) as con:
        assert con.execute("SELECT count(*) FROM raw.dvf_mutations").fetchone() == (10,)


def test_missing_population_blocks(warehouse):  # noqa: F811
    with duckdb.connect(str(warehouse)) as con:
        con.execute("DELETE FROM raw.populations WHERE geo_niveau = 'COM'")
        with pytest.raises(DataQualityError, match="sans population"):
            run_checks(con, NO_MINIMUM)


def test_sqlite_export(warehouse, tmp_path):  # noqa: F811
    target = tmp_path / "marts.sqlite"
    export(warehouse, target)
    with sqlite3.connect(target) as con:
        assert con.execute("SELECT count(*) FROM communes").fetchone() == (1,)


def test_catalogue_counts_resources(warehouse):  # noqa: F811
    with duckdb.connect(str(warehouse)) as con:
        rows = con.execute("SELECT nb_ressources FROM marts.catalogue_datasets").fetchall()
    assert rows == [(1,)] * 5


def test_departements_and_dataset_search(client):
    assert client.get("/departements").json()[0]["code_departement"] == "44"
    found = client.get("/datasets", params={"q": "DVF"}).json()
    assert [d["id"] for d in found] == ["dvf"]
    assert client.get("/datasets", params={"q": "x"}).status_code == 422
