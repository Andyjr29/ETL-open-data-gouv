"""API en lecture seule sur les marts. Documentation OpenAPI : /docs."""

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Any

import duckdb
from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "warehouse.duckdb"
CodeInsee = Annotated[str, "Code INSEE de la commune"]

app = FastAPI(title="Open Data FR", version="0.3.0")


class Commune(BaseModel):
    code_insee: str
    nom: str
    code_departement: str
    annee_population: int | None
    population_municipale: int | None


class Prix(BaseModel):
    code_insee: str
    annee: int
    type_local: str
    nb_ventes: int
    prix_median_m2: float


def get_db() -> Iterator[duckdb.DuckDBPyConnection]:
    with duckdb.connect(os.getenv("WAREHOUSE_PATH", str(DEFAULT_DB)), read_only=True) as con:
        yield con


Db = Annotated[duckdb.DuckDBPyConnection, Depends(get_db)]


def _rows(con: duckdb.DuckDBPyConnection, sql: str, params: list[Any]) -> list[dict[str, Any]]:
    cursor = con.execute(sql, params)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


@app.get("/communes", response_model=list[Commune])
def list_communes(
    db: Db,
    departement: str,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return _rows(
        db,
        "SELECT * FROM marts.communes WHERE code_departement = ? "
        "ORDER BY code_insee LIMIT ? OFFSET ?",
        [departement, limit, offset],
    )


@app.get("/communes/{code_insee}", response_model=Commune)
def get_commune(code_insee: CodeInsee, db: Db):
    rows = _rows(db, "SELECT * FROM marts.communes WHERE code_insee = ?", [code_insee])
    if not rows:
        raise HTTPException(status_code=404, detail="Commune inconnue")
    return rows[0]


@app.get("/communes/{code_insee}/prix", response_model=list[Prix])
def get_prix(code_insee: CodeInsee, db: Db):
    """Prix médian au m². Liste vide si aucune vente exploitable n'est chargée."""
    return _rows(
        db,
        "SELECT * FROM marts.prix_communes WHERE code_insee = ? ORDER BY annee, type_local",
        [code_insee],
    )


class Departement(BaseModel):
    code_departement: str
    nom: str
    code_region: str | None
    region: str | None
    annee_population: int | None
    population_municipale: int | None


class Dataset(BaseModel):
    id: str
    titre: str | None
    organisation: str | None
    licence: str | None
    mis_a_jour_le: str | None
    nb_ressources: int


@app.get("/departements", response_model=list[Departement])
def list_departements(db: Db):
    return _rows(db, "SELECT * FROM marts.departements ORDER BY code_departement", [])


@app.get("/datasets", response_model=list[Dataset])
def search_datasets(
    db: Db,
    q: Annotated[str, Query(min_length=2, description="Texte cherché dans le titre")],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return _rows(
        db,
        "SELECT id, titre, organisation, licence, "
        "CAST(mis_a_jour_le AS VARCHAR) AS mis_a_jour_le, nb_ressources "
        "FROM marts.catalogue_datasets WHERE contains(lower(titre), lower(?)) "
        "ORDER BY mis_a_jour_le DESC LIMIT ?",
        [q, limit],
    )
