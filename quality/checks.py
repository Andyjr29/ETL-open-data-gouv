"""Contrôles SQL bloquants : complétude, unicité, format COG, volume."""

import duckdb

MIN_ROWS = {"ref_communes": 34_000, "ref_departements": 100, "populations": 34_000, "datasets": 1}
MAX_VOLUME_DRIFT = 0.30
VOLUME_TABLES = ("ref_communes", "ref_departements", "populations")

KEYS = {
    "ref_communes": ("com_code",),
    "ref_departements": ("dep_code",),
    "populations": ("geo_millesime", "geo_niveau", "code_geo", "annee", "mesure"),
    "datasets": ("id",),
}


class DataQualityError(RuntimeError):
    pass


def _scalar(con: duckdb.DuckDBPyConnection, sql: str) -> int:
    return con.execute(sql).fetchone()[0]


def run_checks(con: duckdb.DuckDBPyConnection, min_rows: dict[str, int] | None = None) -> None:
    min_rows = MIN_ROWS if min_rows is None else min_rows
    errors: list[str] = []
    counts: dict[str, int] = {}

    for table, keys in KEYS.items():
        columns = ", ".join(keys)
        nulls = " OR ".join(f"{k} IS NULL" for k in keys)
        try:  # une colonne ou table disparue = rupture de schéma
            counts[table] = _scalar(con, f"SELECT count(*) FROM raw.{table}")
            null_count = _scalar(con, f"SELECT count(*) FROM raw.{table} WHERE {nulls}")
            duplicates = _scalar(
                con,
                f"SELECT count(*) FROM (SELECT {columns} FROM raw.{table} "
                f"GROUP BY {columns} HAVING count(*) > 1)",
            )
        except (duckdb.CatalogException, duckdb.BinderException) as exc:
            errors.append(f"{table}: schéma invalide ({exc})")
            continue
        if null_count:
            errors.append(f"{table}: {null_count} clés nulles")
        if duplicates:
            errors.append(f"{table}: {duplicates} clés en doublon")
        if counts[table] < min_rows.get(table, 0):
            errors.append(f"{table}: {counts[table]} lignes (< {min_rows[table]})")

    if not errors:
        bad_cog = _scalar(
            con,
            "SELECT count(*) FROM raw.ref_communes "
            "WHERE NOT regexp_full_match(com_code, '([0-9]{2}|2[AB])[0-9]{3}')",
        )
        if bad_cog:
            errors.append(f"ref_communes: {bad_cog} codes INSEE mal formés")
        missing = _scalar(
            con, "SELECT count(*) FROM raw.populations WHERE valeur IS NULL OR valeur < 0"
        )
        if missing:
            errors.append(f"populations: {missing} valeurs nulles ou négatives")

    con.execute("CREATE SCHEMA IF NOT EXISTS quality")
    con.execute(
        "CREATE TABLE IF NOT EXISTS quality.volume_history "
        "(table_name VARCHAR, row_count BIGINT, checked_at TIMESTAMP DEFAULT current_timestamp)"
    )
    for table in VOLUME_TABLES:
        previous = con.execute(
            "SELECT row_count FROM quality.volume_history WHERE table_name = ? "
            "ORDER BY checked_at DESC LIMIT 1",
            [table],
        ).fetchone()
        if previous and table in counts and previous[0]:
            drift = abs(counts[table] - previous[0]) / previous[0]
            if drift > MAX_VOLUME_DRIFT:
                errors.append(f"{table}: rupture de volume ({drift:.0%})")

    if errors:
        raise DataQualityError("\n".join(errors))

    # L'historique ne retient que les chargements validés.
    for table in VOLUME_TABLES:
        con.execute(
            "INSERT INTO quality.volume_history (table_name, row_count) VALUES (?, ?)",
            [table, counts[table]],
        )
