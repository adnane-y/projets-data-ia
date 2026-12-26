"""Figures du README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BLEU, ORANGE = "#257de0", "#f47230"
TEXTE, DISCRET, GRILLE = "#191919", "#666666", "#e6e6e6"
JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def _creer_figure(titre: str, axe_y: str):
    fig, ax = plt.subplots(figsize=(10, 4.2), layout="constrained")
    ax.set_title(titre, loc="left", color=TEXTE, fontsize=13, pad=28)
    ax.set_ylabel(axe_y, color=DISCRET)
    ax.grid(axis="y", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRILLE)
    ax.tick_params(colors=DISCRET, length=0)
    return fig, ax


def _terminer(fig, ax, chemin: Path) -> None:
    ax.set_ylim(bottom=0)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=2, frameon=False, labelcolor=TEXTE, borderaxespad=0.2)
    fig.savefig(chemin, dpi=160)
    plt.close(fig)


def tracer_semaine(predictions: pd.DataFrame, lundi: str, chemin: Path) -> None:
    debut = pd.Timestamp(lundi)
    semaine = predictions[(predictions.index >= debut) & (predictions.index < debut + pd.Timedelta(days=7))]
    fig, ax = _creer_figure(f"Demande réelle et prédite, semaine du {debut:%d/%m/%Y}", "Trajets par heure")
    ax.plot(semaine.index, semaine["reel"], color=BLEU, linewidth=2, label="Réel")
    ax.plot(semaine.index, semaine["modele"], color=ORANGE, linewidth=2, label="Prédit la veille")
    jours = pd.date_range(debut, periods=7)
    ax.set_xticks(jours + pd.Timedelta(hours=12), [f"{JOURS[j.day_of_week]} {j.day}" for j in jours])
    ax.set_xlim(debut, debut + pd.Timedelta(days=7))
    _terminer(fig, ax, chemin)


def tracer_mae_mensuelle(predictions: pd.DataFrame, chemin: Path) -> None:
    ecarts = predictions[["modele", "reference"]].sub(predictions["reel"], axis=0).abs()
    mae = ecarts.groupby(ecarts.index.month).mean()
    fig, ax = _creer_figure("Erreur moyenne par mois en 2026", "Écart moyen (trajets par heure)")
    ax.bar(mae.index - 0.19, mae["modele"], width=0.35, color=BLEU, label="Modèle")
    ax.bar(
        mae.index + 0.19, mae["reference"], width=0.35, color=ORANGE, label="Référence (même heure, semaine précédente)"
    )
    ax.set_xticks(mae.index, [MOIS[m - 1] for m in mae.index])
    _terminer(fig, ax, chemin)
