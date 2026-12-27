"""Orchestration : ingestion -> contrôles -> publication.

Usage : python -m pipelines.run
"""

import logging
import os
from pathlib import Path

import dlt
import duckdb

from pipelines.datagouv_source import datagouv_source, dvf_source
from pipelines.insee_source import insee_source
from pipelines.ods_source import ods_source
from quality.checks import run_checks

ROOT = Path(__file__).resolve().parents[1]


def run(db_path: Path | None = None, min_rows: dict[str, int] | None = None) -> None:
    db_path = db_path or Path(os.getenv("WAREHOUSE_PATH", ROOT / "data" / "warehouse.duckdb"))
    db_path.parent.mkdir(parents=True, exist_ok=True)

    pipeline = dlt.pipeline(
        pipeline_name="open_data",
        destination=dlt.destinations.duckdb(str(db_path)),
        dataset_name="raw",
        pipelines_dir=str(db_path.parent / ".dlt_pipelines"),
    )
    for source in (ods_source(), insee_source(), datagouv_source(), dvf_source()):
        logging.info("%s", pipeline.run(source))

    with duckdb.connect(str(db_path)) as con:
        run_checks(con, min_rows)  # lève une exception : les marts restent inchangés
        con.execute("BEGIN")
        for script in sorted((ROOT / "sql").glob("*.sql")):
            con.execute(script.read_text(encoding="utf-8"))
        con.execute("COMMIT")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
