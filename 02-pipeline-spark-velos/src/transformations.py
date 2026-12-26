"""Transformations Spark : des fonctions DataFrame -> DataFrame, testables sans fichier."""

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

# Tout est lu en texte : une valeur mal formée est ainsi rejetée en Silver, avec un motif,
# au lieu d'être transformée en NULL sans trace à la lecture.
SCHEMA_BRUT = ", ".join(
    f"{colonne} STRING"
    for colonne in (
        "ride_id", "rideable_type", "started_at", "ended_at",
        "start_station_name", "start_station_id", "end_station_name", "end_station_id",
        "start_lat", "start_lng", "end_lat", "end_lng", "member_casual",
    )
)  # fmt: skip


def dedoublonner(bronze: DataFrame) -> DataFrame:
    """Un trajet qui passe minuit en fin de mois est livré dans deux fichiers : on garde le premier."""
    w = Window.partitionBy("ride_id").orderBy("fichier_source")
    return bronze.withColumn("rang", F.row_number().over(w)).where("rang = 1").drop("rang")


def typer_et_controler(trajets: DataFrame) -> DataFrame:
    """Convertit les types et ajoute `motif_rejet` (NULL si le trajet est valide)."""
    types = trajets.select(
        "ride_id",
        F.col("rideable_type").alias("type_velo"),
        F.expr("try_cast(started_at AS TIMESTAMP)").alias("debut"),
        F.expr("try_cast(ended_at AS TIMESTAMP)").alias("fin"),
        F.col("start_station_id").alias("station_depart_id"),
        F.col("start_station_name").alias("station_depart"),
        F.col("end_station_id").alias("station_arrivee_id"),
        F.col("end_station_name").alias("station_arrivee"),
        (F.col("member_casual") == "member").alias("est_abonne"),
        "fichier_source",
    ).withColumn("duree_min", (F.unix_timestamp("fin") - F.unix_timestamp("debut")) / 60)

    motif = (
        F.when(F.col("debut").isNull() | F.col("fin").isNull(), "date_invalide")
        .when(F.col("duree_min") < 1, "duree_inferieure_1_min")
        .when(F.col("duree_min") > 24 * 60, "duree_superieure_24_h")
        .when(F.col("station_depart_id").isNull(), "station_depart_absente")
        # Les stations du réseau local commencent par JC ou HB. Les autres sont à New York.
        .when(~F.col("station_depart_id").rlike("^(JC|HB)"), "depart_hors_reseau")
    )
    return (
        types.withColumn("motif_rejet", motif).withColumn("annee", F.year("debut")).withColumn("mois", F.month("debut"))
    )


def demande_horaire(silver: DataFrame) -> DataFrame:
    """Nombre de départs par heure sur tout le réseau. Sert d'entrée au projet 03."""
    return (
        silver.groupBy(F.date_trunc("hour", "debut").alias("heure"))
        .agg(
            F.count("*").alias("nb_trajets"),
            F.sum(F.col("est_abonne").cast("int")).alias("nb_trajets_abonnes"),
        )
        .orderBy("heure")
    )


def equilibre_stations(silver: DataFrame) -> DataFrame:
    """Solde arrivées - départs : une station très négative se vide et doit être réapprovisionnée."""
    # Une station peut être renommée : on garde son nom le plus récent.
    departs = silver.groupBy(F.col("station_depart_id").alias("station_id")).agg(
        F.max_by("station_depart", "debut").alias("station"),
        F.count("*").alias("nb_departs"),
    )
    arrivees = silver.groupBy(F.col("station_arrivee_id").alias("station_id")).agg(F.count("*").alias("nb_arrivees"))
    return (
        departs.join(arrivees, "station_id", "left")
        .fillna(0, ["nb_arrivees"])
        .withColumn("solde", F.col("nb_arrivees") - F.col("nb_departs"))
        .orderBy("solde")
    )


def top_trajets_par_mois(silver: DataFrame, n: int = 5) -> DataFrame:
    """Les n liaisons les plus fréquentes de chaque mois."""
    w = Window.partitionBy("annee", "mois").orderBy(F.desc("nb_trajets"), "station_depart_id", "station_arrivee_id")
    return (
        silver.where("station_arrivee_id IS NOT NULL")
        .groupBy("annee", "mois", "station_depart_id", "station_arrivee_id")
        .agg(F.count("*").alias("nb_trajets"), F.round(F.median("duree_min"), 1).alias("duree_mediane_min"))
        .withColumn("rang", F.row_number().over(w))
        .where(F.col("rang") <= n)
        .orderBy("annee", "mois", "rang")
    )
