"""Chargement des données et construction des variables explicatives."""

import urllib.request
from pathlib import Path

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

RACINE = Path(__file__).resolve().parent.parent
DEMANDE = RACINE.parent / "02-pipeline-spark-velos" / "data" / "gold" / "demande_horaire"
# Station météo NOAA de l'aéroport de Newark, à une dizaine de kilomètres du réseau.
URL_METEO = "https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/USW00014734.csv"

CALENDRIER = ["heure_jour", "jour_semaine", "jour_annee", "est_ferie"]
HISTORIQUE = ["il_y_a_24h", "il_y_a_7j", "moyenne_7j"]
METEO = ["temp_max", "temp_min", "pluie_mm", "vent_ms", "neige_sol_mm"]


def charger_demande(chemin: Path = DEMANDE) -> pd.Series:
    if not chemin.exists():
        raise SystemExit("Données absentes : lancez d'abord le pipeline du projet 02.")
    demande = pd.read_parquet(chemin).set_index("heure")["nb_trajets"]
    return completer_heures(demande)


def completer_heures(demande: pd.Series) -> pd.Series:
    """Une heure sans trajet n'apparaît pas dans la table Gold : on la remet, avec la valeur 0."""
    demande.index = pd.DatetimeIndex(demande.index).tz_localize(None).as_unit("ns")
    heures = pd.date_range(demande.index.min(), demande.index.max(), freq="h")
    return demande.reindex(heures, fill_value=0).astype(float)


def charger_meteo() -> pd.DataFrame:
    """Météo quotidienne. NOAA livre les températures, la pluie et le vent en dixièmes d'unité."""
    fichier = RACINE / "data" / "meteo_newark.csv"
    if not fichier.exists():
        fichier.parent.mkdir(exist_ok=True)
        urllib.request.urlretrieve(URL_METEO, fichier)
    brut = pd.read_csv(fichier, usecols=["DATE", "ELEMENT", "DATA_VALUE"], dtype={"DATE": str})
    brut = brut[brut["DATE"] >= "20240101"]
    meteo = brut.pivot(index="DATE", columns="ELEMENT", values="DATA_VALUE")
    meteo.index = pd.to_datetime(meteo.index, format="%Y%m%d").as_unit("ns")
    return pd.DataFrame(
        {
            "temp_max": meteo["TMAX"] / 10,
            "temp_min": meteo["TMIN"] / 10,
            "pluie_mm": meteo["PRCP"] / 10,
            "vent_ms": meteo["AWND"] / 10,
            "neige_sol_mm": meteo["SNWD"],
        }
    )


def construire_variables(demande: pd.Series, meteo: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par heure. L'historique s'arrête 24 h avant l'heure prédite.

    La prévision est faite la veille au soir pour toute la journée du lendemain :
    utiliser une donnée plus récente (l'heure précédente, par exemple) serait une fuite
    d'information, car elle ne serait pas encore connue au moment de prédire.
    """
    df = pd.DataFrame({"demande": demande})
    index = df.index
    feries = USFederalHolidayCalendar().holidays(index.min(), index.max())
    df["heure_jour"] = index.hour
    df["jour_semaine"] = index.day_of_week
    df["jour_annee"] = index.day_of_year
    df["est_ferie"] = index.normalize().isin(feries).astype(int)
    df["il_y_a_24h"] = demande.shift(24)
    df["il_y_a_7j"] = demande.shift(7 * 24)
    df["moyenne_7j"] = sum(demande.shift(24 * j) for j in range(1, 8)) / 7
    for colonne in METEO:
        df[colonne] = meteo[colonne].reindex(index.normalize()).to_numpy()
    return df.dropna(subset=HISTORIQUE)
