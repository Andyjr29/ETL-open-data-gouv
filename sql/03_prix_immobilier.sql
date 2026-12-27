-- DVF code Paris, Lyon et Marseille par arrondissement : retour au code commune.
CREATE OR REPLACE TABLE marts.prix_communes AS
WITH lignes AS (
    -- Les lignes identiques (plusieurs natures de culture) ne comptent qu'une fois.
    SELECT DISTINCT
        id_mutation,
        year(date_mutation) AS annee,
        CASE
            WHEN code_commune BETWEEN '75101' AND '75120' THEN '75056'
            WHEN code_commune BETWEEN '69381' AND '69389' THEN '69123'
            WHEN code_commune BETWEEN '13201' AND '13216' THEN '13055'
            ELSE code_commune
        END AS code_insee,
        valeur_fonciere,
        id_parcelle,
        numero_disposition,
        type_local,
        surface_reelle_bati,
        nombre_pieces_principales
    FROM raw.dvf_mutations
    WHERE nature_mutation = 'Vente'
),
ventes AS (
    -- Une seule habitation et aucun autre local bâti (hors dépendances) :
    -- sinon le prix global n'est pas attribuable à une surface.
    SELECT
        id_mutation,
        annee,
        min(code_insee) AS code_insee,
        max(type_local) FILTER (WHERE type_local IN ('Appartement', 'Maison')) AS type_local,
        max(valeur_fonciere) AS valeur,
        max(surface_reelle_bati) FILTER (
            WHERE type_local IN ('Appartement', 'Maison')
        ) AS surface
    FROM lignes
    GROUP BY id_mutation, annee
    HAVING count(*) FILTER (WHERE type_local IN ('Appartement', 'Maison')) = 1
        AND count(*) FILTER (WHERE type_local = 'Local industriel. commercial ou assimilé') = 0
)
SELECT
    code_insee,
    annee,
    type_local,
    count(*) AS nb_ventes,
    round(median(valeur / surface)) AS prix_median_m2
FROM ventes
WHERE valeur > 1000 AND surface >= 9
GROUP BY code_insee, annee, type_local;
