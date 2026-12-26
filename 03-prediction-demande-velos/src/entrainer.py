"""Prédit la demande horaire de vélos pour le lendemain et compare le modèle à une référence.

Usage : python src/entrainer.py
"""

import json

import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error

from donnees import CALENDRIER, HISTORIQUE, METEO, RACINE, charger_demande, charger_meteo, construire_variables
from graphiques import tracer_mae_mensuelle, tracer_semaine

# Découpage chronologique : on ne mélange jamais le futur avec le passé.
DEBUT_VALIDATION = "2025-07-01"  # sert à choisir les réglages
DEBUT_TEST = "2026-01-01"  # utilisé une seule fois, pour le résultat final

REGLAGES = [
    {"learning_rate": 0.05, "max_iter": 300, "min_samples_leaf": 20},
    {"learning_rate": 0.05, "max_iter": 300, "min_samples_leaf": 80},
    {"learning_rate": 0.05, "max_iter": 800, "min_samples_leaf": 40},
    {"learning_rate": 0.02, "max_iter": 800, "min_samples_leaf": 40},
]


def creer_modele(reglage: dict) -> HistGradientBoostingRegressor:
    # La perte de Poisson convient à des comptages : elle interdit les prédictions négatives.
    # early_stopping est désactivé car il tire sa validation au hasard, sans respecter le temps.
    return HistGradientBoostingRegressor(loss="poisson", early_stopping=False, random_state=0, **reglage)


def decouper(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return (
        df[df.index < DEBUT_VALIDATION],
        df[(df.index >= DEBUT_VALIDATION) & (df.index < DEBUT_TEST)],
        df[df.index >= DEBUT_TEST],
    )


def choisir_reglage(train: pd.DataFrame, validation: pd.DataFrame, variables: list[str]) -> dict:
    def erreur(reglage: dict) -> float:
        modele = creer_modele(reglage).fit(train[variables], train["demande"])
        return mean_absolute_error(validation["demande"], modele.predict(validation[variables]))

    return min(REGLAGES, key=erreur)


def main() -> None:
    df = construire_variables(charger_demande(), charger_meteo())
    train, validation, test = decouper(df)
    print(f"Heures : train {len(train)}, validation {len(validation)}, test {len(test)}")

    predictions = pd.DataFrame({"reel": test["demande"], "reference": test["il_y_a_7j"]})
    jeux = {"sans_meteo": CALENDRIER + HISTORIQUE, "modele": CALENDRIER + HISTORIQUE + METEO}
    for nom, variables in jeux.items():
        reglage = choisir_reglage(train, validation, variables)
        complet = pd.concat([train, validation])
        modele = creer_modele(reglage).fit(complet[variables], complet["demande"])
        predictions[nom] = modele.predict(test[variables])
        print(f"{nom} : réglage retenu {reglage}")

    demande_moyenne = test["demande"].mean()
    resultats = {}
    for nom in ("reference", "sans_meteo", "modele"):
        mae = mean_absolute_error(predictions["reel"], predictions[nom])
        biais = (predictions[nom] - predictions["reel"]).mean()
        resultats[nom] = {
            "mae": round(mae, 1),
            "mae_pct_demande_moyenne": round(100 * mae / demande_moyenne, 1),
            "biais": round(biais, 1),
        }
    print(pd.DataFrame(resultats).T.to_string())

    importance = permutation_importance(
        modele, test[variables], test["demande"], scoring="neg_mean_absolute_error", n_repeats=3, random_state=0
    )
    print("\nHausse de la MAE quand la variable est mélangée :")
    print(pd.Series(importance.importances_mean, variables).sort_values(ascending=False).round(1).to_string())

    (RACINE / "resultats.json").write_text(json.dumps(resultats, indent=2) + "\n")
    (RACINE / "figures").mkdir(exist_ok=True)
    tracer_semaine(predictions, "2026-09-14", RACINE / "figures" / "semaine.png")
    tracer_mae_mensuelle(predictions, RACINE / "figures" / "mae_mensuelle.png")


if __name__ == "__main__":
    main()
