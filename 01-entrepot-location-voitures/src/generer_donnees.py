"""Génère les fichiers CSV sources d'une agence de location de voitures.

Les données sont fictives. Des défauts sont ajoutés volontairement (doublons, dates
incohérentes, véhicules inconnus, casse variable) pour que l'étape de nettoyage
ait un vrai travail à faire. Le résultat est reproductible grâce à la graine.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

DEBUT = date(2024, 1, 1)
FIN = date(2025, 12, 31)
VILLES = ["Casablanca", "Fès", "Rabat", "Marrakech", "Tanger"]
MODELES = [
    ("Dacia Logan", "Economique", 250),
    ("Renault Clio", "Economique", 280),
    ("Peugeot 308", "Compacte", 380),
    ("Volkswagen Golf", "Compacte", 420),
    ("Dacia Duster", "SUV", 500),
    ("Hyundai Tucson", "SUV", 650),
    ("Mercedes Classe C", "Premium", 1100),
]


def premiers_du_mois() -> list[date]:
    return [date(a, m, 1) for a in (DEBUT.year, FIN.year) for m in range(1, 13)]


def generer_clients(rng: random.Random, n: int) -> list[dict]:
    clients = []
    for i in range(1, n + 1):
        ville = rng.choice(VILLES)
        email = f"client{i}@example.com"
        if rng.random() < 0.10:  # défaut : casse et espaces incohérents
            ville, email = f" {ville.upper()} ", email.upper()
        clients.append(
            {
                "client_id": i,
                "email": email,
                "ville": ville,
                "date_inscription": DEBUT - timedelta(days=rng.randint(0, 700)),
            }
        )
    return clients


def generer_vehicules(rng: random.Random, n: int) -> list[dict]:
    """Une photo du parc au 1er de chaque mois : c'est là que les tarifs évoluent."""
    photos = []
    for vehicule_id in range(1, n + 1):
        modele, categorie, tarif = rng.choice(MODELES)
        agence = rng.choice(VILLES)
        for mois in premiers_du_mois():
            if mois > DEBUT and rng.random() < 0.08:
                tarif = round(tarif * rng.choice([0.95, 1.05, 1.10]))
            photos.append(
                {
                    "date_photo": mois,
                    "vehicule_id": vehicule_id,
                    "modele": modele,
                    "categorie": categorie,
                    "agence": agence,
                    "tarif_jour": tarif,
                }
            )
    return photos


def generer_contrats(rng: random.Random, clients: list[dict], photos: list[dict]) -> list[dict]:
    tarifs = {(p["vehicule_id"], p["date_photo"]): p["tarif_jour"] for p in photos}
    contrats = []
    for vehicule_id in sorted({p["vehicule_id"] for p in photos}):
        jour = DEBUT + timedelta(days=rng.randint(0, 10))
        while jour <= FIN:
            duree = rng.randint(1, 10)
            retard = rng.randint(1, 3) if rng.random() < 0.12 else 0
            tarif = tarifs[(vehicule_id, jour.replace(day=1))]
            contrats.append(
                {
                    "contrat_id": len(contrats) + 1,
                    "client_id": rng.choice(clients)["client_id"],
                    "vehicule_id": vehicule_id,
                    "date_debut": jour,
                    "date_fin_prevue": jour + timedelta(days=duree),
                    "date_retour": jour + timedelta(days=duree + retard),
                    "montant": (duree + retard) * tarif,
                }
            )
            # En été, les véhicules restent moins longtemps au parking.
            pause = rng.randint(0, 3) if jour.month in (7, 8) else rng.randint(0, 9)
            jour += timedelta(days=duree + retard + pause)
    return contrats


def ajouter_defauts(rng: random.Random, contrats: list[dict]) -> list[dict]:
    """Ajoute des lignes fautives sans toucher aux contrats valides."""
    fautifs = []
    prochain_id = len(contrats) + 1
    for modele in rng.sample(contrats, 30):
        fautifs.append({**modele, "contrat_id": prochain_id, "vehicule_id": 9999})
        prochain_id += 1
    for modele in rng.sample(contrats, 20):
        retour = modele["date_debut"] - timedelta(days=2)
        fautifs.append({**modele, "contrat_id": prochain_id, "date_retour": retour})
        prochain_id += 1
    doublons = [dict(c) for c in rng.sample(contrats, 40)]
    lignes = contrats + fautifs + doublons
    rng.shuffle(lignes)
    return lignes


def ecrire_csv(chemin: Path, lignes: list[dict]) -> None:
    with chemin.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(lignes[0]))
        writer.writeheader()
        writer.writerows(lignes)


def generer(dossier: Path, nb_clients: int = 800, nb_vehicules: int = 120, graine: int = 42) -> None:
    rng = random.Random(graine)
    dossier.mkdir(parents=True, exist_ok=True)
    clients = generer_clients(rng, nb_clients)
    photos = generer_vehicules(rng, nb_vehicules)
    contrats = ajouter_defauts(rng, generer_contrats(rng, clients, photos))
    ecrire_csv(dossier / "clients.csv", clients)
    ecrire_csv(dossier / "vehicules.csv", photos)
    ecrire_csv(dossier / "contrats.csv", contrats)
