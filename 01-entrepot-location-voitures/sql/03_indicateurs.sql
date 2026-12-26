-- Indicateurs prêts pour un outil de BI.

CREATE OR REPLACE VIEW kpi_categorie AS
SELECT
    v.categorie,
    count(*)                                               AS nb_locations,
    sum(f.montant)                                         AS chiffre_affaires,
    round(avg(f.nb_jours), 1)                              AS duree_moyenne_jours,
    round(100.0 * avg((f.jours_retard > 0)::INTEGER), 1)   AS taux_retard_pct
FROM fait_location f
JOIN dim_vehicule v USING (vehicule_sk)
GROUP BY v.categorie
ORDER BY chiffre_affaires DESC;

-- Taux d'occupation : jours loués / jours disponibles. Une location à cheval sur deux mois
-- est répartie jour par jour grâce à la jointure sur dim_date (jour de retour non compté).
CREATE OR REPLACE VIEW kpi_occupation_mensuelle AS
WITH jours_loues AS (
    SELECT d.annee, d.mois, count(*) AS nb_loues
    FROM fait_location f
    JOIN dim_date d ON d.date_jour >= f.date_debut AND d.date_jour < f.date_retour
    GROUP BY ALL
),
jours_disponibles AS (
    SELECT annee, mois, count(*) * (SELECT count(DISTINCT vehicule_id) FROM dim_vehicule) AS nb_dispo
    FROM dim_date
    GROUP BY ALL
)
SELECT annee, mois, round(100.0 * coalesce(nb_loues, 0) / nb_dispo, 1) AS taux_occupation_pct
FROM jours_disponibles
LEFT JOIN jours_loues USING (annee, mois)
ORDER BY annee, mois;
