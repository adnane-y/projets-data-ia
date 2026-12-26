import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pipeline import creer_session, executer, verifier

COLONNES = [
    "ride_id", "rideable_type", "started_at", "ended_at",
    "start_station_name", "start_station_id", "end_station_name", "end_station_id",
    "start_lat", "start_lng", "end_lat", "end_lng", "member_casual",
]  # fmt: skip


def trajet(ride_id, debut, fin, depart="JC001", arrivee="HB001", nom="Gare"):
    return [
        ride_id,
        "classic_bike",
        debut,
        fin,
        nom,
        depart,
        "Port",
        arrivee,
        "40.7",
        "-74.0",
        "40.7",
        "-74.0",
        "member",
    ]


MAI = [
    trajet("A", "2024-05-01 08:10:00", "2024-05-01 08:20:00"),
    trajet("B", "2024-05-01 08:50:00", "2024-05-01 09:00:00"),
    trajet("MINUIT", "2024-05-31 23:50:00", "2024-06-01 00:10:00"),
    trajet("NEGATIF", "2024-05-02 08:10:00", "2024-05-02 08:00:00"),
    trajet("LONG", "2024-05-02 08:00:00", "2024-05-04 08:00:00"),
    trajet("SANS_STATION", "2024-05-02 08:00:00", "2024-05-02 08:10:00", depart=""),
    trajet("NEW_YORK", "2024-05-02 08:00:00", "2024-05-02 08:10:00", depart="5329.03"),
    trajet("DATE", "pas une date", "2024-05-02 08:10:00"),
]
# À partir de juin 2024, les dates réelles contiennent des millisecondes.
JUIN = [
    trajet("MINUIT", "2024-05-31 23:50:00.123", "2024-06-01 00:10:00.456"),
    trajet("C", "2024-06-01 10:00:00.500", "2024-06-01 10:05:00.500", "HB001", "JC001", "Port"),
    trajet("D", "2024-06-02 10:00:00.500", "2024-06-02 10:05:00.500", nom="Gare centrale"),
]


@pytest.fixture(scope="module")
def spark():
    session = creer_session(memoire="1g")
    yield session
    session.stop()


@pytest.fixture(scope="module")
def resultat(spark, tmp_path_factory):
    donnees = tmp_path_factory.mktemp("data")
    (donnees / "raw").mkdir()
    for mois, lignes in (("202405", MAI), ("202406", JUIN)):
        with (donnees / "raw" / f"JC-{mois}.csv").open("w", newline="") as f:
            csv.writer(f).writerows([COLONNES, *lignes])
    return donnees, executer(spark, donnees)


def test_bilan_des_couches(resultat):
    assert resultat[1] == {"bronze": 11, "doublons": 1, "rejets": 5, "silver": 5, "gold": 5}


def test_motifs_de_rejet(spark, resultat):
    lignes = spark.read.parquet(str(resultat[0] / "rejets")).collect()
    assert {r.ride_id: r.motif_rejet for r in lignes} == {
        "NEGATIF": "duree_inferieure_1_min",
        "LONG": "duree_superieure_24_h",
        "SANS_STATION": "station_depart_absente",
        "NEW_YORK": "depart_hors_reseau",
        "DATE": "date_invalide",
    }


def test_demande_horaire(spark, resultat):
    lignes = spark.read.parquet(str(resultat[0] / "gold" / "demande_horaire")).collect()
    assert {str(r.heure): r.nb_trajets for r in lignes}["2024-05-01 08:00:00"] == 2


def test_solde_et_nom_le_plus_recent(spark, resultat):
    lignes = spark.read.parquet(str(resultat[0] / "gold" / "equilibre_stations")).collect()
    assert {r.station_id: (r.station, r.solde) for r in lignes} == {
        "JC001": ("Gare centrale", 1 - 4),
        "HB001": ("Port", 4 - 1),
    }


def test_relancer_le_pipeline_donne_le_meme_bilan(spark, resultat):
    assert executer(spark, resultat[0]) == resultat[1]


def test_verifier_refuse_une_perte_de_lignes():
    with pytest.raises(ValueError, match="Bronze et Silver"):
        verifier({"bronze": 10, "doublons": 0, "rejets": 1, "silver": 8, "gold": 8})
