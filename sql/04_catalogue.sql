CREATE OR REPLACE TABLE marts.catalogue_datasets AS
SELECT
    d.id,
    d.title AS titre,
    d.organization AS organisation,
    d.license AS licence,
    d.updated_at AS mis_a_jour_le,
    count(r.id) AS nb_ressources
FROM raw.datasets AS d
LEFT JOIN raw.datasets__resources AS r ON r._dlt_parent_id = d._dlt_id
GROUP BY ALL;
