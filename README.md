# ETL Open Data gouv — Entrepôt de données publiques françaises

[![CI](https://github.com/Andyjr29/ETL-open-data-gouv/actions/workflows/ci.yml/badge.svg)](https://github.com/Andyjr29/ETL-open-data-gouv/actions/workflows/ci.yml)

<!-- deploiement:debut -->
[![API](https://img.shields.io/website?url=https%3A%2F%2Fetl-open-data-gouv-api.onrender.com%2Fdocs&label=API&up_message=en%20ligne&down_message=hors%20ligne)](https://etl-open-data-gouv-api.onrender.com/docs) [![Portail](https://img.shields.io/website?url=https%3A%2F%2Fetl-open-data-gouv-portail.onrender.com%2F&label=Portail&up_message=en%20ligne&down_message=hors%20ligne)](https://etl-open-data-gouv-portail.onrender.com/)

- **API :** https://etl-open-data-gouv-api.onrender.com/docs
- **Portail :** https://etl-open-data-gouv-portail.onrender.com/
<!-- deploiement:fin -->

Ce projet ingère des données publiques issues de data.gouv.fr, de l'INSEE et d'Opendatasoft, les contrôle et les réunit dans un entrepôt DuckDB joint par les codes INSEE (COG). La chaîne repose sur dlt, DuckDB, FastAPI, Datasette et GitHub Actions.

L'objectif est d'intégrer 3 portails et au moins 10 tables, avec un rafraîchissement quotidien, des contrôles qui bloquent la publication de données invalides et une exposition par API et portail.

## Résultats

<!-- resultats:debut -->
Résultats générés le 28/12/2026 par `pipelines/report.py`.

### Volumétrie

| Table | Lignes |
| --- | --- |
| `raw.ref_communes` | 34 888 |
| `raw.ref_departements` | 109 |
| `raw.populations` | 34 958 |
| `raw.datasets` | 421 |
| `raw.datasets__resources` | 1 942 |
| `raw.dvf_mutations` | 467 238 |
| `marts.communes` | 34 888 |
| `marts.departements` | 109 |
| `marts.prix_communes` | 2 244 |
| `marts.catalogue_datasets` | 421 |

### Couverture des populations

| Niveau | Total | Avec population | Couverture |
| --- | --- | --- | --- |
| Communes | 34 888 | 34 858 | 99,9 % |
| Départements et collectivités | 109 | 100 | 91,7 % |

### Prix médian au m² (DVF)

| Commune | Type | Année | Ventes | Prix médian (€/m²) |
| --- | --- | --- | --- | --- |
| Bordeaux | Appartement | 2025 | 3 435 | 4 121 |
| Bordeaux | Maison | 2025 | 1 085 | 4 847 |
| Lille | Appartement | 2025 | 2 545 | 3 705 |
| Lille | Maison | 2025 | 924 | 2 779 |
| Lyon | Appartement | 2025 | 6 719 | 4 464 |
| Lyon | Maison | 2025 | 184 | 5 375 |
| Nantes | Appartement | 2025 | 3 996 | 3 385 |
| Nantes | Maison | 2025 | 1 010 | 4 102 |
| Paris | Appartement | 2025 | 29 221 | 9 689 |
| Paris | Maison | 2025 | 153 | 12 861 |
<!-- resultats:fin -->

### Analyse des écarts

| Objectif | État | Réserve |
|---|---|---|
| 3 portails | Atteint | |
| 10 tables | Atteint | 6 tables brutes et 4 tables analytiques |
| Mise à jour quotidienne | Planifiée dans GitHub Actions | Seul le catalogue data.gouv.fr est incrémental, les autres sources sont rechargées |
| Contrôles bloquants | En place pour les tables `marts` | La couche `raw` est chargée avant les contrôles |
| API et portail | Disponibles en local et dans Colab ; déploiement Render configuré | Offre gratuite avec mise en veille |

## Architecture

```
data.gouv.fr (catalogue, DVF)    INSEE Melodi    Opendatasoft (COG)
               \                      |                 /
                        ingestion dlt  ──>  DuckDB (raw)
                                              |
                                              v
                              contrôles qualité (bloquants)
                                              |
                                              v
                              SQL  ──>  DuckDB (marts)
                                        /            \
                                       v              v
                                  API FastAPI    SQLite ──> Datasette
```

## Structure du dépôt

```
ETL-open-data-gouv/
├── .github/workflows/     # CI et ingestion quotidienne
├── api/                   # FastAPI et métadonnées Datasette
├── data/                  # non versionné
├── notebooks/             # un notebook Colab par sprint
├── pipelines/             # sources dlt, orchestration, export, rapport
├── quality/               # contrôles SQL
├── sql/                   # construction des tables marts
├── tests/
├── pyproject.toml
├── LICENSE
├── render.yaml            # déploiement Render
└── README.md
```

## Utilisation

### Installation avec `uv`

```bash
git clone https://github.com/Andyjr29/ETL-open-data-gouv.git
cd ETL-open-data-gouv
uv sync --extra dev --extra portal
uv run python -m pipelines.run
```

### Installation avec `pip`

```bash
git clone https://github.com/Andyjr29/ETL-open-data-gouv.git
cd ETL-open-data-gouv
python -m venv .venv
source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install "dlt[duckdb]>=1.34,<2" duckdb pyarrow pandas fastapi uvicorn "datasette<1" pytest httpx ruff
python -m pipelines.run
```

### API et portail

Après l'ingestion, dans l'environnement activé (ou avec le préfixe `uv run`) :

```bash
uvicorn api.main:app                 # documentation sur http://127.0.0.1:8000/docs
python -m pipelines.export_sqlite
datasette data/marts.sqlite -m api/datasette.json
```

| Route | Contenu |
|---|---|
| `/departements` | Départements et population |
| `/communes?departement=33` | Communes d'un département |
| `/communes/{code_insee}` | Une commune |
| `/communes/{code_insee}/prix` | Prix médian au m² |
| `/datasets?q=dvf` | Recherche dans le catalogue |

### Contrôle qualité

```bash
ruff check . && pytest -q
```

Avec `uv` : `uv run ruff check . && uv run pytest -q`.

### Notebooks

Sur Google Colab, ajouter le secret `GITHUB_TOKEN` (avec le droit de modifier les workflows si nécessaire), puis exécuter les notebooks dans l'ordre des sprints.

## Déploiement

`render.yaml` décrit deux services web Render gratuits : l'API et le portail Datasette.

1. Sur [render.com](https://render.com), choisir **New → Blueprint** et sélectionner ce dépôt.
2. Chaque build lance le pipeline, contrôles compris, puis démarre le service.
3. Pour le rafraîchissement quotidien, créer un Deploy Hook par service et l'enregistrer dans les secrets GitHub Actions `RENDER_HOOK_API` et `RENDER_HOOK_PORTAIL`.
4. Ajouter les liens et badges : `python -m pipelines.report --api URL --portail URL`.

## Méthodologie

- **Ingestion :** catalogue data.gouv.fr en incrémental (fusion sur `id`), 2 pages de 50 jeux par thème au maximum ; DVF remplacée par lot (année, département) ; populations et référentiel rechargés en entier.
- **Publication :** les tables `marts` sont reconstruites dans une transaction, seulement si les contrôles passent.
- **Contrôles :** clés nulles ou en doublon, format des codes communes, volume minimal, écart de volume de plus de 30 % avec le dernier chargement validé, population manquante, plus de 2 % de communes DVF inconnues.
- **Population :** population municipale (`PMUN`), année la plus récente disponible.
- **Prix au m² :** ventes avec un seul appartement ou une seule maison, sans local d'activité, valeur supérieure à 1 000 € et surface d'au moins 9 m² ; médiane par commune, année et type. Les arrondissements de Paris, Lyon et Marseille sont rattachés à leur commune.

## Limites

- Sur Render, un service gratuit s'endort après 15 minutes sans trafic et met environ une minute à redémarrer.
- Sur Render, la base est reconstruite à chaque build : le contrôle d'écart de volume n'y a pas d'historique.
- DVF couvre ici 2025 et les départements 33, 44, 59, 69 et 75.
- Le prix au m² attribue la valeur totale de la vente à l'habitation, dépendances et terrain compris.
- Un prix calculé sur peu de ventes est peu fiable.
- Aucun contrôle de plausibilité des prix n'est encore en place.
- Certaines collectivités d'outre-mer n'ont pas de population dans le jeu INSEE utilisé.
- La base de l'ingestion quotidienne est conservée dans le cache GitHub Actions, qui n'est pas un stockage durable.

## Auteur

**Anderson SIMO**
- GitHub : [@Andyjr29](https://github.com/Andyjr29)
- LinkedIn : [Anderson SIMO](https://www.linkedin.com/in/anderson-simo-987b7a227/)

## Licence

MIT pour le code.

Les données restent soumises aux conditions de réutilisation de leur portail : data.gouv.fr (dont les DVF géolocalisées), INSEE et Opendatasoft.
