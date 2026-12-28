"""Met à jour les zones balisées du README.

Résultats : python -m pipelines.report
Liens en ligne : python -m pipelines.report --api URL --portail URL
"""

import argparse
from datetime import date
from pathlib import Path
from urllib.parse import quote

import duckdb

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- resultats:debut -->", "<!-- resultats:fin -->"
LINKS_START, LINKS_END = "<!-- deploiement:debut -->", "<!-- deploiement:fin -->"
TABLES = (
    "raw.ref_communes",
    "raw.ref_departements",
    "raw.populations",
    "raw.datasets",
    "raw.datasets__resources",
    "raw.dvf_mutations",
    "marts.communes",
    "marts.departements",
    "marts.prix_communes",
    "marts.catalogue_datasets",
)


def _num(value: float | None) -> str:
    return "n.d." if value is None else f"{value:,.0f}".replace(",", " ")


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def build_results(con: duckdb.DuckDBPyConnection) -> str:
    volumes = [
        [f"`{t}`", _num(con.execute(f"SELECT count(*) FROM {t}").fetchone()[0])] for t in TABLES
    ]
    coverage = []
    for label, table in (
        ("Communes", "communes"),
        ("Départements et collectivités", "departements"),
    ):
        total, filled = con.execute(
            f"SELECT count(*), count(population_municipale) FROM marts.{table}"
        ).fetchone()
        share = f"{filled / total:.1%}".replace(".", ",").replace("%", " %") if total else "n.d."
        coverage.append([label, _num(total), _num(filled), share])
    prices = con.execute(
        """
        SELECT c.nom, p.type_local, p.annee, p.nb_ventes, p.prix_median_m2
        FROM marts.prix_communes AS p
        JOIN marts.communes AS c USING (code_insee)
        WHERE p.code_insee IN ('75056', '69123', '59350', '44109', '33063')
        ORDER BY c.nom, p.annee, p.type_local
        """
    ).fetchall()
    price_rows = [[n, t, str(a), _num(v), _num(p)] for n, t, a, v, p in prices]

    return "\n\n".join(
        [
            f"Résultats générés le {date.today():%d/%m/%Y} par `pipelines/report.py`.",
            "### Volumétrie",
            _table(["Table", "Lignes"], volumes),
            "### Couverture des populations",
            _table(["Niveau", "Total", "Avec population", "Couverture"], coverage),
            "### Prix médian au m² (DVF)",
            _table(["Commune", "Type", "Année", "Ventes", "Prix médian (€/m²)"], price_rows),
        ]
    )


def _replace(readme: Path, start: str, end: str, content: str) -> None:
    text = readme.read_text(encoding="utf-8")
    head, rest = text.split(start)
    _, tail = rest.split(end)
    readme.write_text(f"{head}{start}\n{content}\n{end}{tail}", encoding="utf-8")


def update_readme(db: Path = ROOT / "data" / "warehouse.duckdb", readme: Path = ROOT / "README.md"):
    with duckdb.connect(str(db), read_only=True) as con:
        _replace(readme, START, END, build_results(con))


def update_links(api: str, portal: str, readme: Path = ROOT / "README.md") -> None:
    """Badges shields.io : ils indiquent si chaque service répond."""
    badges, links = [], []
    for label, url, page in (("API", api, "/docs"), ("Portail", portal, "/")):
        base = url.rstrip("/")
        image = (
            f"https://img.shields.io/website?url={quote(base + page, safe='')}"
            f"&label={label}&up_message=en%20ligne&down_message=hors%20ligne"
        )
        badges.append(f"[![{label}]({image})]({base}{page})")
        links.append(f"- **{label} :** {base}{page}")
    _replace(readme, LINKS_START, LINKS_END, " ".join(badges) + "\n\n" + "\n".join(links))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api")
    parser.add_argument("--portail")
    args = parser.parse_args()
    if bool(args.api) != bool(args.portail):
        parser.error("--api et --portail vont ensemble")
    if args.api:
        update_links(args.api, args.portail)
    else:
        update_readme()


if __name__ == "__main__":
    main()
