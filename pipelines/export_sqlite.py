"""Exporte les marts vers SQLite pour Datasette : python -m pipelines.export_sqlite"""

import sqlite3
from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parents[1] / "data"


def export(source: Path = DATA / "warehouse.duckdb", target: Path = DATA / "marts.sqlite") -> None:
    target.unlink(missing_ok=True)
    lite = sqlite3.connect(target)
    with duckdb.connect(str(source), read_only=True) as duck, lite:
        tables = duck.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'marts'"
        ).fetchall()
        for (table,) in tables:
            frame = duck.execute(f'SELECT * FROM marts."{table}"').df()
            frame.to_sql(table, lite, index=False)
    lite.close()


if __name__ == "__main__":
    export()
