CREATE OR REPLACE TABLE marts.communes AS
WITH pop AS (
    SELECT code_geo, annee, valeur
    FROM raw.populations
    WHERE geo_niveau = 'COM' AND mesure = 'PMUN'
    QUALIFY row_number() OVER (
        PARTITION BY code_geo ORDER BY annee DESC, geo_millesime DESC
    ) = 1
)
SELECT
    c.com_code AS code_insee,
    c.com_name AS nom,
    c.dep_code AS code_departement,
    pop.annee AS annee_population,
    CAST(pop.valeur AS BIGINT) AS population_municipale
FROM raw.ref_communes AS c
LEFT JOIN pop ON pop.code_geo = c.com_code;
