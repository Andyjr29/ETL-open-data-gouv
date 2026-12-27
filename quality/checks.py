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


def _check_coverage(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Population obligatoire en métropole et dans les DROM 971 à 974."""
    missing = _scalar(
        con,
        """
        SELECT count(*) FROM raw.ref_communes AS c
        WHERE left(c.com_code, 3) NOT IN ('975', '976', '977', '978')
          AND left(c.com_code, 2) <> '98'
          AND NOT EXISTS (
              SELECT 1 FROM raw.populations AS p
              WHERE p.geo_niveau = 'COM' AND p.mesure = 'PMUN' AND p.code_geo = c.com_code
          )
        """,
    )
    return [f"populations: {missing} communes sans population"] if missing else []


def _check_dvf(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Pas d'unicité ici : une mutation DVF occupe légitimement plusieurs lignes."""
    try:
        total, invalid = con.execute(
            "SELECT count(*), count(*) FILTER (WHERE id_mutation IS NULL "
            "OR date_mutation IS NULL OR code_commune IS NULL) FROM raw.dvf_mutations"
        ).fetchone()
    except (duckdb.CatalogException, duckdb.BinderException) as exc:
        return [f"dvf_mutations: schéma invalide ({exc})"]
    if not total:
        return ["dvf_mutations: table vide"]
    if invalid:
        return [f"dvf_mutations: {invalid} lignes sans clé, date ou commune"]
    # Détecte un décalage de millésime COG entre DVF et le référentiel.
    unknown = con.execute(
        """
        SELECT coalesce(avg(CASE WHEN c.com_code IS NULL THEN 1.0 ELSE 0 END), 0)
        FROM raw.dvf_mutations AS d
        LEFT JOIN raw.ref_communes AS c ON c.com_code = d.code_commune
        WHERE NOT (
            d.code_commune BETWEEN '75101' AND '75120'
            OR d.code_commune BETWEEN '69381' AND '69389'
            OR d.code_commune BETWEEN '13201' AND '13216'
        )
        """
    ).fetchone()[0]
    return [f"dvf_mutations: {unknown:.1%} de communes inconnues"] if unknown > 0.02 else []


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

    if not errors:
        errors += _check_coverage(con)
        errors += _check_dvf(con)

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
