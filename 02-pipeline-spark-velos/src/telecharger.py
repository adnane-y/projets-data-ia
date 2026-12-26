"""Télécharge les trajets Citi Bike de Jersey City / Hoboken (données publiques réelles).

Usage : python src/telecharger.py 2024-01 2026-11
Un mois déjà présent n'est pas téléchargé une seconde fois.
"""

import re
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://s3.amazonaws.com/tripdata"
DESTINATION = Path(__file__).resolve().parent.parent / "data" / "raw"


def lister_archives(debut: str, fin: str) -> dict[str, str]:
    """Renvoie {mois: nom du fichier}. On lit la liste du bucket car le nommage varie."""
    with urllib.request.urlopen(f"{URL}?list-type=2&prefix=JC-20") as reponse:
        noms = re.findall(r"<Key>(JC-(\d{6})-[^<]+\.zip)</Key>", reponse.read().decode())
    return {mois: nom for nom, mois in noms if debut <= mois <= fin}


def telecharger(mois: str, nom: str) -> None:
    csv = DESTINATION / f"JC-{mois}.csv"
    if csv.exists():
        print(f"{mois} : déjà présent")
        return
    archive = DESTINATION / nom
    urllib.request.urlretrieve(f"{URL}/{nom}", archive)
    with zipfile.ZipFile(archive) as z:
        membres = [m for m in z.namelist() if m.endswith(".csv") and "__MACOSX" not in m]
        if len(membres) != 1:
            raise ValueError(f"{nom} : 1 fichier CSV attendu, {len(membres)} trouvés")
        csv.write_bytes(z.read(membres[0]))
    archive.unlink()
    print(f"{mois} : {csv.stat().st_size / 1e6:.0f} Mo")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    DESTINATION.mkdir(parents=True, exist_ok=True)
    for mois, nom in lister_archives(*(a.replace("-", "") for a in sys.argv[1:])).items():
        telecharger(mois, nom)
