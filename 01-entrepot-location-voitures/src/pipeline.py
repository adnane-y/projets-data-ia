"""Pipeline ELT : CSV -> tables brutes -> staging -> schéma en étoile -> indicateurs.

Usage : python src/pipeline.py
"""

from pathlib import Path

import duckdb

from generer_donnees import generer

RACINE = Path(__file__).resolve().parent.parent
SOURCES = ("clients", "vehicules", "contrats")

# Chaque contrôle est une requête qui compte les anomalies : 0 = succès.
CONTROLES = {
    "aucun contrat perdu entre le brut et l'entrepôt": """
        SELECT (SELECT count(DISTINCT contrat_id) FROM raw_contrats)
             - (SELECT count(*) FROM rejets_contrats)
             - (SELECT count(*) FROM fait_location)""",
    "contrat_id unique dans la table de faits": """
        SELECT count(*) - count(DISTINCT contrat_id) FROM fait_location""",
    "chaque location a un client connu": """
        SELECT count(*) FROM fait_location ANTI JOIN dim_client USING (client_id)""",
    "périodes de tarif sans chevauchement": """
        SELECT count(*) FROM dim_vehicule a JOIN dim_vehicule b
          ON a.vehicule_id = b.vehicule_id AND a.version < b.version
         AND a.valide_au > b.valide_du""",
    "montant facturé = jours x tarif historisé": """
        SELECT count(*) FROM fait_location JOIN dim_vehicule USING (vehicule_sk)
        WHERE montant <> nb_jours * tarif_jour""",
    "un véhicule n'est jamais loué deux fois le même jour": """
        SELECT count(*) FROM (
            SELECT date_debut, lag(date_retour) OVER (
                PARTITION BY vehicule_id ORDER BY date_debut) AS retour_precedent
            FROM fait_location JOIN dim_vehicule USING (vehicule_sk))
        WHERE date_debut < retour_precedent""",
}


def charger_brut(con: duckdb.DuckDBPyConnection, dossier: Path) -> None:
    """Charge les CSV sans transformation : tout reste en texte."""
    for nom in SOURCES:
        con.execute(
            f"CREATE OR REPLACE TABLE raw_{nom} AS SELECT * FROM read_csv(?, all_varchar = true, header = true)",
            [str(dossier / f"{nom}.csv")],
        )


def transformer(con: duckdb.DuckDBPyConnection) -> None:
    for script in sorted((RACINE / "sql").glob("*.sql")):
        con.execute(script.read_text(encoding="utf-8"))


def controler(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    return {nom: con.execute(sql).fetchall()[0][0] for nom, sql in CONTROLES.items()}


def main() -> None:
    donnees = RACINE / "data"
    generer(donnees / "raw")
    with duckdb.connect(str(donnees / "entrepot.duckdb")) as con:
        charger_brut(con, donnees / "raw")
        transformer(con)

        resultats = controler(con)
        print("Contrôles qualité")
        for nom, anomalies in resultats.items():
            print(f"  [{'OK' if anomalies == 0 else 'ÉCHEC'}] {nom}")
        if any(resultats.values()):
            raise SystemExit("Pipeline arrêté : au moins un contrôle a échoué.")

        print("\nContrats rejetés")
        print(con.sql("SELECT motif_rejet, count(*) AS nb FROM rejets_contrats GROUP BY 1 ORDER BY 1"))
        print("Indicateurs par catégorie")
        print(con.sql("FROM kpi_categorie"))
        print("Taux d'occupation 2025")
        print(con.sql("FROM kpi_occupation_mensuelle WHERE annee = 2025"))


if __name__ == "__main__":
    main()
