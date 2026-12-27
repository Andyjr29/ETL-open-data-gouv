CREATE SCHEMA IF NOT EXISTS marts;

CREATE OR REPLACE TABLE marts.departements AS
WITH pop AS (
    SELECT code_geo, annee, valeur
    FROM raw.populations
    WHERE geo_niveau = 'DEP' AND mesure = 'PMUN'
    QUALIFY row_number() OVER (
        PARTITION BY code_geo ORDER BY annee DESC, geo_millesime DESC
    ) = 1
)
SELECT
    d.dep_code AS code_departement,
    d.dep_name AS nom,
    d.reg_code AS code_region,
    d.reg_name AS region,
    pop.annee AS annee_population,
    CAST(pop.valeur AS BIGINT) AS population_municipale
FROM raw.ref_departements AS d
LEFT JOIN pop ON pop.code_geo = d.dep_code;
