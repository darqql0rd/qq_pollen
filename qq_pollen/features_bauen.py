"""Feature-Tabellen für mehrere Pollenarten bauen.

Führt Notebook 03 für jede Art zweimal aus (Wetter am Zieltag gemessen und als Prognose).
Ergebnis: data/processed/features_<art>.parquet und features_<art>_prognose.parquet.
Die ausgeführten Notebooks landen zur Kontrolle in data/processed/laeufe/.

Aufruf im Ordner qq_pollen:
    ..\\.venv\\Scripts\\python.exe features_bauen.py              alle 7 Arten
    ..\\.venv\\Scripts\\python.exe features_bauen.py graeser      nur Gräser
    ..\\.venv\\Scripts\\python.exe features_bauen.py birke esche  mehrere Arten

Voraussetzung: Notebooks 01 und 01b wurden ausgeführt.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

from src.config import POLLEN

sys.stdout.reconfigure(encoding="utf-8")   # Umlaute auch in der Git-Bash richtig anzeigen

ORDNER = Path(__file__).resolve().parent
NOTEBOOK = ORDNER / "notebooks" / "03_features.ipynb"
LAEUFE = ORDNER / "data" / "processed" / "laeufe"


def baue(art: str, modus: str) -> None:
    env = {**os.environ, "ART": art, "WETTER_QUELLE": modus}
    start = time.time()
    lauf = subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", str(NOTEBOOK),
                           "--ExecutePreprocessor.timeout=1800", "--output-dir", str(LAEUFE), "--output", f"03_{art}_{modus}.ipynb"],
                          env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if lauf.returncode != 0:
        print(lauf.stderr[-3000:])
        sys.exit(f"Fehler bei {art} / {modus} – Details oben")
    print(f"  {art:8s} {modus:8s} fertig ({time.time() - start:.0f} s)")


if __name__ == "__main__":
    arten = sys.argv[1:] or POLLEN
    unbekannt = [a for a in arten if a not in POLLEN]
    if unbekannt:
        sys.exit(f"Unbekannte Pollenart(en): {unbekannt}. Möglich: {POLLEN}")
    LAEUFE.mkdir(parents=True, exist_ok=True)
    print("Baue Feature-Tabellen für:", ", ".join(arten))
    for art in arten:
        for modus in ["messung", "prognose"]:
            baue(art, modus)
    print("Fertig. Tabellen in data/processed/, ausgeführte Notebooks in data/processed/laeufe/")
