import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from generer_donnees import generer
from pipeline import charger_brut, controler, transformer


@pytest.fixture
def con(tmp_path):
    generer(tmp_path, nb_clients=50, nb_vehicules=10)
    con = duckdb.connect()
    charger_brut(con, tmp_path)
    transformer(con)
    yield con
    con.close()


def test_tous_les_controles_passent(con):
    assert set(controler(con).values()) == {0}


def test_les_defauts_injectes_sont_tous_rejetes(con):
    rejets = dict(con.execute("SELECT motif_rejet, count(*) FROM rejets_contrats GROUP BY 1").fetchall())
    assert rejets == {"vehicule_inconnu": 30, "dates_incoherentes": 20}


def test_villes_normalisees(con):
    villes = {v for (v,) in con.execute("SELECT DISTINCT ville FROM dim_client").fetchall()}
    assert villes <= {"Casablanca", "Fès", "Rabat", "Marrakech", "Tanger"}


def test_relancer_le_pipeline_ne_change_rien(con):
    avant = con.execute("SELECT count(*), sum(montant) FROM fait_location").fetchall()
    transformer(con)
    assert con.execute("SELECT count(*), sum(montant) FROM fait_location").fetchall() == avant


def test_historique_quand_un_tarif_revient_a_sa_valeur_initiale(con):
    """100 -> 120 -> 100 doit donner trois périodes, pas deux."""
    con.execute("DELETE FROM raw_vehicules")
    con.execute("""
        INSERT INTO raw_vehicules VALUES
        ('2024-01-01', '1', 'Clio', 'Economique', 'Rabat', '100'),
        ('2024-02-01', '1', 'Clio', 'Economique', 'Rabat', '120'),
        ('2024-03-01', '1', 'Clio', 'Economique', 'Rabat', '100')""")
    transformer(con)
    periodes = con.execute("SELECT version, tarif_jour, valide_du::VARCHAR FROM dim_vehicule ORDER BY 1").fetchall()
    assert periodes == [(1, 100, "2024-01-01"), (2, 120, "2024-02-01"), (3, 100, "2024-03-01")]


def test_un_controle_detecte_une_anomalie(con):
    con.execute("UPDATE fait_location SET montant = montant + 1 WHERE contrat_id = 1")
    assert controler(con)["montant facturé = jours x tarif historisé"] == 1
