# 03 - Prédire la demande de vélos du lendemain

Chaque soir, combien de vélos seront empruntés le lendemain, heure par heure, sur le réseau de Jersey City et Hoboken ?

```bash
# après avoir lancé le projet 02
python src/entrainer.py
pytest
```

## Résultats

Test sur janvier à novembre 2026, période jamais utilisée pour l'entraînement ni pour les réglages.

| Méthode | Erreur moyenne (trajets par heure) | En % de la demande moyenne |
|---|---:|---:|
| Référence : même heure, semaine précédente | 33,4 | 28,5 % |
| Modèle sans météo | 23,9 | 20,4 % |
| **Modèle avec météo** | **18,3** | **15,6 %** |

![Demande réelle et prédite sur une semaine](figures/semaine.png)

![Erreur moyenne par mois](figures/mae_mensuelle.png)

## Méthode

- **Variables** : calendrier (heure, jour, fériés), historique (24 h avant, 7 jours avant, moyenne sur 7 jours) et météo du jour.
- **Modèle** : gradient boosting (`HistGradientBoostingRegressor`) avec une perte de Poisson, adaptée à des comptages.
- **Découpage chronologique** : entraînement jusqu'à juin 2025, choix des réglages sur juillet à décembre 2025, puis test sur 2026. Un découpage au hasard mélangerait le futur et le passé.
- **Pas de fuite dans l'historique** : il s'arrête 24 h avant l'heure prédite. Un test modifie la demande du jour prédit et vérifie qu'aucune variable ne change.

## Limites

- **La météo utilisée est celle observée, pas une prévision.** En conditions réelles, l'erreur se situerait donc sans doute entre celle du modèle avec météo et celle du modèle sans météo.
- La prédiction porte sur tout le réseau, pas sur chaque station.
- Le modèle n'est pas réentraîné pendant 2026.
