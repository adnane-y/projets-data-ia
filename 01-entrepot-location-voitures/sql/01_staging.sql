-- Staging : typage, nettoyage du texte, dédoublonnage et mise à l'écart des lignes invalides.

CREATE OR REPLACE TABLE stg_clients AS
SELECT
    client_id::INTEGER            AS client_id,
    lower(trim(email))            AS email,
    upper(left(trim(ville), 1)) || lower(substr(trim(ville), 2)) AS ville,
    date_inscription::DATE        AS date_inscription
FROM raw_clients;

CREATE OR REPLACE TABLE stg_vehicules AS
SELECT
    date_photo::DATE      AS date_photo,
    vehicule_id::INTEGER  AS vehicule_id,
    modele, categorie, agence,
    tarif_jour::INTEGER   AS tarif_jour
FROM raw_vehicules;

-- Un contrat livré deux fois n'est gardé qu'une fois. Chaque contrat reçoit ensuite
-- un motif de rejet, ou NULL s'il est valide.
CREATE OR REPLACE TABLE stg_contrats_controles AS
WITH types AS (
    SELECT
        contrat_id::INTEGER     AS contrat_id,
        client_id::INTEGER      AS client_id,
        vehicule_id::INTEGER    AS vehicule_id,
        date_debut::DATE        AS date_debut,
        date_fin_prevue::DATE   AS date_fin_prevue,
        date_retour::DATE       AS date_retour,
        montant::INTEGER        AS montant
    FROM raw_contrats
),
uniques AS (
    SELECT *
    FROM types
    QUALIFY row_number() OVER (PARTITION BY contrat_id ORDER BY date_debut) = 1
)
SELECT
    u.*,
    CASE
        WHEN u.vehicule_id NOT IN (SELECT vehicule_id FROM stg_vehicules) THEN 'vehicule_inconnu'
        WHEN u.client_id NOT IN (SELECT client_id FROM stg_clients)       THEN 'client_inconnu'
        WHEN u.date_retour < u.date_debut                                THEN 'dates_incoherentes'
    END AS motif_rejet
FROM uniques u;

CREATE OR REPLACE TABLE rejets_contrats AS
SELECT * FROM stg_contrats_controles WHERE motif_rejet IS NOT NULL;

CREATE OR REPLACE TABLE stg_contrats AS
SELECT * EXCLUDE (motif_rejet) FROM stg_contrats_controles WHERE motif_rejet IS NULL;
