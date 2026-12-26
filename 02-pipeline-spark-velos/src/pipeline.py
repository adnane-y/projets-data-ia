"""Pipeline Spark en trois couches : Bronze (brut) -> Silver (propre) -> Gold (indicateurs).

Usage : python src/pipeline.py
"""

import time
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

import transformations as t

DONNEES = Path(__file__).resolve().parent.parent / "data"


def creer_session(memoire: str = "4g") -> SparkSession:
    return (
        SparkSession.builder.appName("velos")
        .master("local[*]")
        .config("spark.driver.memory", memoire)
        .config("spark.sql.shuffle.partitions", "8")  # 200 par défaut : trop pour une seule machine
        .config("spark.sql.session.timeZone", "UTC")  # les heures locales sont gardées telles quelles
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )


def ecrire(df: DataFrame, chemin: Path, partitions: tuple[str, ...] = ()) -> None:
    """Le mode overwrite rend le pipeline idempotent : le relancer ne crée pas de doublons."""
    df.write.mode("overwrite").partitionBy(*partitions).parquet(str(chemin))


def executer(spark: SparkSession, donnees: Path) -> dict[str, int]:
    # Bronze : copie fidèle des CSV en Parquet, avec le fichier d'origine.
    brut = spark.read.csv(str(donnees / "raw" / "*.csv"), header=True, schema=t.SCHEMA_BRUT)
    ecrire(brut.withColumn("fichier_source", F.col("_metadata.file_name")), donnees / "bronze")
    bronze = spark.read.parquet(str(donnees / "bronze"))

    # Silver : trajets uniques, typés et valides. Les rejets sont conservés à part.
    controles = t.typer_et_controler(t.dedoublonner(bronze)).cache()
    rejets = controles.where("motif_rejet IS NOT NULL")
    # repartition : un seul fichier par mois au lieu de nombreux petits fichiers.
    valides = controles.where("motif_rejet IS NULL").drop("motif_rejet").repartition("annee", "mois")
    ecrire(rejets, donnees / "rejets")
    ecrire(valides, donnees / "silver", ("annee", "mois"))
    silver = spark.read.parquet(str(donnees / "silver"))

    # Gold : tables d'indicateurs.
    ecrire(t.demande_horaire(silver).coalesce(1), donnees / "gold" / "demande_horaire")
    ecrire(t.equilibre_stations(silver).coalesce(1), donnees / "gold" / "equilibre_stations")
    ecrire(t.top_trajets_par_mois(silver).coalesce(1), donnees / "gold" / "top_trajets")

    bilan = {
        "bronze": bronze.count(),
        "doublons": bronze.count() - controles.count(),
        "rejets": rejets.count(),
        "silver": silver.count(),
        "gold": spark.read.parquet(str(donnees / "gold" / "demande_horaire")).agg(F.sum("nb_trajets")).first()[0],
    }
    controles.unpersist()
    verifier(bilan)
    return bilan


def verifier(bilan: dict[str, int]) -> None:
    """Aucune ligne ne doit disparaître sans explication entre deux couches."""
    if bilan["bronze"] != bilan["doublons"] + bilan["rejets"] + bilan["silver"]:
        raise ValueError(f"Lignes perdues entre Bronze et Silver : {bilan}")
    if bilan["silver"] != bilan["gold"]:
        raise ValueError(f"Lignes perdues entre Silver et Gold : {bilan}")


def main() -> None:
    debut = time.time()
    spark = creer_session()
    spark.sparkContext.setLogLevel("ERROR")
    bilan = executer(spark, DONNEES)
    print(f"Pipeline terminé en {time.time() - debut:.0f} s")
    for couche, nb in bilan.items():
        print(f"  {couche:<9}{nb:>10,}".replace(",", " "))
    spark.read.parquet(str(DONNEES / "rejets")).groupBy("motif_rejet").count().orderBy("motif_rejet").show(
        truncate=False
    )
    spark.read.parquet(str(DONNEES / "gold" / "equilibre_stations")).orderBy("solde").show(5, truncate=False)
    spark.read.parquet(str(DONNEES / "gold" / "equilibre_stations")).orderBy(F.desc("solde")).show(5, truncate=False)
    spark.read.parquet(str(DONNEES / "gold" / "top_trajets")).orderBy("annee", "mois", "rang").show(5, truncate=False)
    spark.stop()


if __name__ == "__main__":
    main()
