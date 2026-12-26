import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from donnees import CALENDRIER, HISTORIQUE, METEO, completer_heures, construire_variables
from entrainer import REGLAGES, creer_modele, decouper


@pytest.fixture
def demande():
    index = pd.date_range("2025-06-20", "2025-07-10 23:00", freq="h")
    return pd.Series(np.arange(len(index), dtype=float), index=index)


@pytest.fixture
def meteo(demande):
    jours = pd.date_range(demande.index.min().normalize(), demande.index.max().normalize())
    return pd.DataFrame({c: np.arange(len(jours), dtype=float) for c in METEO}, index=jours)


def test_les_heures_vides_valent_zero():
    index = pd.to_datetime(["2025-01-01 00:00", "2025-01-01 03:00"])
    assert completer_heures(pd.Series([5, 7], index=index)).tolist() == [5, 0, 0, 7]


def test_valeurs_de_l_historique(demande, meteo):
    ligne = construire_variables(demande, meteo).iloc[-1]
    assert ligne["il_y_a_24h"] == ligne["demande"] - 24
    assert ligne["il_y_a_7j"] == ligne["demande"] - 168
    assert ligne["moyenne_7j"] == ligne["demande"] - 24 * 4


def test_aucune_fuite_du_jour_predit(demande, meteo):
    """Modifier la demande du dernier jour ne doit changer aucune variable de ce jour."""
    variables = CALENDRIER + HISTORIQUE + METEO
    modifiee = demande.copy()
    modifiee.iloc[-24:] = 9999
    avant = construire_variables(demande, meteo)[variables].iloc[-24:]
    apres = construire_variables(modifiee, meteo)[variables].iloc[-24:]
    pd.testing.assert_frame_equal(avant, apres)


def test_jour_ferie(demande, meteo):
    df = construire_variables(demande, meteo)
    assert df.loc["2025-07-04", "est_ferie"].eq(1).all()
    assert df.loc["2025-07-03", "est_ferie"].eq(0).all()


def test_decoupage_chronologique():
    df = pd.DataFrame({"x": 0}, index=pd.date_range("2025-01-01", "2026-06-01", freq="D"))
    train, validation, test = decouper(df)
    assert train.index.max() < validation.index.min() <= validation.index.max() < test.index.min()
    assert len(train) + len(validation) + len(test) == len(df)


def test_predictions_positives(demande, meteo):
    df = construire_variables(demande, meteo)
    variables = CALENDRIER + HISTORIQUE
    modele = creer_modele(REGLAGES[0]).fit(df[variables], df["demande"])
    assert (modele.predict(df[variables]) >= 0).all()
