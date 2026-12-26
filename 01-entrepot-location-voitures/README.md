# 01 - Entrepôt de données pour une agence de location de voitures

Des fichiers CSV imparfaits deviennent un schéma en étoile prêt pour l'analyse.

```bash
python src/pipeline.py   # génère les données, construit l'entrepôt, affiche les indicateurs
pytest
```

## Modèle

```mermaid
erDiagram
    dim_client ||--o{ fait_location : loue
    dim_vehicule ||--o{ fait_location : concerne
    dim_date ||--o{ fait_location : "jours loués"
    fait_location {
        int contrat_id
        int client_id
        int vehicule_sk
        date date_debut
        date date_retour
        int nb_jours
        int jours_retard
        int montant
    }
    dim_vehicule {
        int vehicule_sk
        int vehicule_id
        int version
        int tarif_jour
        date valide_du
        date valide_au
    }
```

1. **Brut** : les CSV sont chargés en texte, sans modification.
2. **Staging** ([`01_staging.sql`](sql/01_staging.sql)) : typage, nettoyage, dédoublonnage. Les contrats invalides vont dans `rejets_contrats` avec un motif.
3. **Entrepôt** ([`02_entrepot.sql`](sql/02_entrepot.sql)) : dimensions et table de faits.
4. **Indicateurs** ([`03_indicateurs.sql`](sql/03_indicateurs.sql)) : chiffre d'affaires, retards, taux d'occupation.

## Choix techniques

- **Historique des tarifs (SCD de type 2).** Si le tarif d'une voiture change, les anciennes locations doivent garder l'ancien prix. `dim_vehicule` a donc une ligne par période de tarif, calculée avec `lag`, une somme cumulée et `lead`.
- **Contrôles qualité.** Six requêtes comptent les anomalies après chaque exécution, et le pipeline s'arrête si l'une d'elles n'est pas à zéro. L'une vérifie que chaque montant correspond aux jours loués multipliés par le tarif historisé.
- **Occupation répartie par jour.** Une location à cheval sur deux mois compte dans chacun, grâce à la jointure avec `dim_date`.

## Limites

Les données sont fictives : les indicateurs montrent que le modèle fonctionne, pas une réalité commerciale. L'entrepôt est reconstruit entièrement à chaque exécution, ce qui suffit à ce volume. Un chargement incrémental serait l'étape suivante.
