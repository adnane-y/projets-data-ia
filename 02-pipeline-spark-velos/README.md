# 02 - Pipeline Spark sur 3 millions de trajets de vélos

Pipeline PySpark sur les trajets réels Citi Bike de Jersey City et Hoboken, de janvier 2024 à novembre 2026.

```bash
python src/telecharger.py 2024-01 2026-11   # environ 620 Mo de CSV
python src/pipeline.py
pytest
```

## Architecture

```mermaid
flowchart LR
    CSV[35 fichiers CSV] --> B[Bronze<br/>copie brute en Parquet]
    B --> S[Silver<br/>unique, typé, valide]
    B --> R[Rejets<br/>avec motif]
    S --> G1[Gold<br/>demande horaire]
    S --> G2[Gold<br/>équilibre des stations]
    S --> G3[Gold<br/>top 5 des liaisons par mois]
```

## Résultats

| Étape | Lignes |
|---|---:|
| Bronze | 2 993 966 |
| Doublons retirés | 42 |
| Rejets | 8 761 |
| Silver | 2 985 163 |

Le pipeline s'exécute en 42 secondes sur une machine de 4 cœurs, et 619 Mo de CSV deviennent 123 Mo de Parquet en Silver.

**Constat métier :** sur la période, la station Grove St PATH, reliée au métro, a reçu 8 185 trajets de plus qu'elle n'en a vu partir. Oakland Ave a le solde inverse, avec 4 717 arrivées de moins que de départs. Ces deux stations sont des candidates pour les camions de rééquilibrage.

## Problèmes trouvés dans les données

| Problème | Traitement |
|---|---|
| Des trajets qui passent minuit en fin de mois sont livrés dans deux fichiers | Dédoublonnage par `ride_id` |
| Les dates ont des millisecondes à partir de juin 2024 | `try_cast` accepte les deux formats |
| 7 230 trajets durent moins d'une minute, dont certains une durée négative | Rejet avec motif |
| 1 277 trajets durent plus de 24 heures | Rejet avec motif |
| 146 trajets partent d'une station de New York | Rejet avec motif |
| 108 trajets n'ont pas de station de départ | Rejet avec motif |
| Deux stations changent de nom | Regroupement par identifiant, nom le plus récent |

## Choix techniques

- **Lecture en texte, typage en Silver.** Une valeur illisible est rejetée avec un motif au lieu de devenir `NULL` en silence.
- **Bilan des lignes.** Le pipeline échoue si Bronze n'est pas égal à doublons + rejets + Silver.
- **Partitions par mois, un fichier par partition.** Une requête sur un mois ne lit que ce mois, et `repartition` évite les nombreux petits fichiers.
- **Idempotence.** Relancer le pipeline donne le même résultat, et un test le vérifie.

## Limites

Spark tourne ici en local. Ce volume tiendrait aussi dans DuckDB : l'intérêt est d'écrire un code transposable sur un cluster. Chaque exécution retraite tous les mois.
