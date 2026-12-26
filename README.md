# Projets Data Engineering & IA

Trois projets autour de la mobilité, de la modélisation SQL à la prédiction.

| Projet | Sujet | Outils | Résultat |
|---|---|---|---|
| [01 - Entrepôt de données](01-entrepot-location-voitures) | Location de voitures : nettoyage, schéma en étoile, historique des tarifs | SQL, DuckDB, Python | 6 contrôles qualité automatiques |
| [02 - Pipeline Spark](02-pipeline-spark-velos) | Trajets de vélos en libre-service : couches Bronze, Silver, Gold | PySpark, Parquet | 2,99 millions de trajets réels traités |
| [03 - Prédiction](03-prediction-demande-velos) | Demande de vélos heure par heure, la veille pour le lendemain | scikit-learn, pandas | Erreur réduite de 45 % par rapport à la référence |

```mermaid
flowchart LR
    A[CSV de l'agence, fictifs] --> B[Projet 01<br/>Entrepôt SQL]
    C[Trajets Citi Bike, réels] --> D[Projet 02<br/>Pipeline Spark]
    D -- demande horaire --> E[Projet 03<br/>Prédiction]
    F[Météo NOAA, réelle] --> E
```

## Lancer les projets

Il faut Python 3.11 ou plus, et Java 17 ou 21 pour Spark. Sous Windows, le plus simple est d'utiliser WSL.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r 01-entrepot-location-voitures/requirements.txt \
            -r 02-pipeline-spark-velos/requirements.txt \
            -r 03-prediction-demande-velos/requirements.txt
```

Chaque dossier contient ensuite ses propres instructions. Le projet 03 utilise la sortie du projet 02.
Les tests se lancent avec `pytest` dans chaque dossier, sans téléchargement. GitHub Actions les exécute à chaque push.

## Données

- Trajets : [Citi Bike System Data](https://citibikenyc.com/system-data), secteur Jersey City et Hoboken.
- Météo : [NOAA GHCN-Daily](https://registry.opendata.aws/noaa-ghcn/), station de l'aéroport de Newark.
- Location de voitures : données fictives générées par le projet.

Les données ne sont pas stockées dans ce dépôt : les scripts les téléchargent ou les génèrent.

Projets réalisés avec l'aide d'un assistant IA (Claude Code).
