-- Entrepôt : schéma en étoile (3 dimensions, 1 table de faits).

CREATE OR REPLACE TABLE dim_date AS
SELECT
    jour::DATE        AS date_jour,
    year(jour)        AS annee,
    month(jour)       AS mois,
    isodow(jour) >= 6 AS est_weekend
FROM generate_series(DATE '2024-01-01', DATE '2025-12-31', INTERVAL 1 DAY) AS s(jour);

CREATE OR REPLACE TABLE dim_client AS
SELECT client_id, email, ville, date_inscription FROM stg_clients;

-- Dimension historisée (SCD de type 2) : une ligne par véhicule et par période de tarif.
-- 1. lag() repère les mois où le tarif change ;
-- 2. la somme cumulée des changements numérote les périodes ;
-- 3. lead() donne la fin de chaque période (exclue).
CREATE OR REPLACE TABLE dim_vehicule AS
WITH changements AS (
    SELECT
        *,
        CASE
            WHEN tarif_jour IS DISTINCT FROM lag(tarif_jour) OVER w THEN 1 ELSE 0
        END AS est_changement
    FROM stg_vehicules
    WINDOW w AS (PARTITION BY vehicule_id ORDER BY date_photo)
),
numerotees AS (
    SELECT
        *,
        sum(est_changement) OVER (PARTITION BY vehicule_id ORDER BY date_photo) AS version
    FROM changements
),
periodes AS (
    SELECT
        vehicule_id, version, modele, categorie, agence, tarif_jour,
        min(date_photo) AS valide_du
    FROM numerotees
    GROUP BY ALL
)
SELECT
    row_number() OVER (ORDER BY vehicule_id, version) AS vehicule_sk,
    vehicule_id, version::INTEGER AS version, modele, categorie, agence, tarif_jour,
    valide_du,
    coalesce(
        lead(valide_du) OVER (PARTITION BY vehicule_id ORDER BY version),
        DATE '9999-12-31'
    ) AS valide_au
FROM periodes;

-- Grain : un contrat. Le contrat pointe vers la version du véhicule valable à son début.
CREATE OR REPLACE TABLE fait_location AS
SELECT
    c.contrat_id,
    c.client_id,
    v.vehicule_sk,
    c.date_debut,
    c.date_retour,
    date_diff('day', c.date_debut, c.date_retour)                      AS nb_jours,
    greatest(date_diff('day', c.date_fin_prevue, c.date_retour), 0)    AS jours_retard,
    c.montant
FROM stg_contrats c
JOIN dim_vehicule v
  ON v.vehicule_id = c.vehicule_id
 AND c.date_debut >= v.valide_du
 AND c.date_debut <  v.valide_au;
