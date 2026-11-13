"""Endgültige Modelle für den täglichen Lauf trainieren und speichern.

Pro Pollenart ein XGBoost mit genau den Einstellungen aus Notebook 06 (B_xgb_d5), trainiert auf allen
gemessenen Jahren der Feature-Tabelle (bis und mit 2026). Am Modell selbst wird nichts geändert:
es ist das in NB 06 getestete Verfahren, nur mit den neuesten Daten.

Ergebnis:
    modelle/<art>.json   XGBoost-Modell (save_model)
    modelle/info.json    Merkmale, Einstellungen, Trainingsjahre, Zeilen, Versionen, Datum

Kontrolle vor dem Speichern: Für jede Art wird dasselbe Verfahren einmal wie in NB 06 trainiert (bis 2025)
und auf Test 2026 bewertet. Das Ergebnis muss mit ergebnisse/<art>/test_2026.csv übereinstimmen,
sonst bricht das Skript ab. So ist sicher, dass hier dasselbe Modell entsteht wie in NB 06.

Aufruf im Ordner qq_pollen:
    ..\\.venv\\Scripts\\python.exe modelle_trainieren.py            alle 7 Arten
    ..\\.venv\\Scripts\\python.exe modelle_trainieren.py birke      nur Birke

Voraussetzung: features_bauen.py wurde ausgeführt.
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from src.bewertung import bewerte, MIN_TAGE
from src.config import POLLEN, LABELS
from src.features import merkmal_liste

sys.stdout.reconfigure(encoding="utf-8")

ORDNER = Path(__file__).resolve().parent
DATA = ORDNER / "data" / "processed"
ERGEBNISSE = ORDNER / "ergebnisse"
MODELLE = ORDNER / "modelle"
ZIEL = "ziel_klasse"

# Gleiche Einstellungen wie NB 05/06 (B_xgb_d5). Hier nicht ändern: das ist das getestete Modell.
XGB_EINSTELLUNGEN = dict(objective="multi:softprob", n_estimators=400, learning_rate=0.05, min_child_weight=5,
                         subsample=0.8, colsample_bytree=0.8, tree_method="hist", n_jobs=-1, random_state=42, max_depth=5)
ALTES_KRITERIUM = {"birke", "graeser"}   # wie NB 06


def trainiere(train: pd.DataFrame, features) -> XGBClassifier:
    return XGBClassifier(**XGB_EINSTELLUNGEN).fit(train[features], train[ZIEL],
                                                  sample_weight=compute_sample_weight("balanced", train[ZIEL]))


def kontrolle_nb06(art: str, M: pd.DataFrame, features) -> str:
    """Wie NB 06: Training bis 2025 (train + valid), Test 2026 mit Prognosen; Vergleich mit test_2026.csv."""
    datei = ERGEBNISSE / art / "test_2026.csv"
    if not datei.exists():
        return "keine test_2026.csv – Kontrolle übersprungen"
    Pr = pd.read_parquet(DATA / f"features_{art}_prognose.parquet")
    test = Pr[Pr["split"] == "test"]
    modell = trainiere(M[M["split"].isin(["train", "valid"])], features)
    regel = None if art in ALTES_KRITERIUM else MIN_TAGE
    neu = bewerte(test[ZIEL], modell.predict(test[features]), test["station"], min_tage=regel).loc["gesamt"]
    alt = pd.read_csv(datei).set_index("ebene").loc["gesamt"]
    for k in ["n", "f1_macro", "recall_stark+", "precision_stark+"]:
        if not np.isclose(float(neu[k]), float(alt[k]), atol=1e-9, equal_nan=True):
            sys.exit(f"{art}: Kontrolle gegen NB 06 fehlgeschlagen bei {k}: neu {neu[k]} / gespeichert {alt[k]}")
    return f"wie NB 06 (Test 2026 F1 macro {float(neu['f1_macro']):.3f})"


if __name__ == "__main__":
    arten = sys.argv[1:] or POLLEN
    unbekannt = [a for a in arten if a not in POLLEN]
    if unbekannt:
        sys.exit(f"Unbekannte Pollenart(en): {unbekannt}. Möglich: {POLLEN}")
    MODELLE.mkdir(exist_ok=True)
    info_datei = MODELLE / "info.json"
    info = json.loads(info_datei.read_text(encoding="utf-8")) if info_datei.exists() else {}
    info["_allgemein"] = {"erstellt": datetime.now().isoformat(timespec="seconds"),
                          "xgboost": xgboost.__version__, "sklearn": sklearn.__version__, "pandas": pd.__version__,
                          "einstellungen": {**XGB_EINSTELLUNGEN, "gewichte": "balanced"},
                          "klassen": dict(enumerate(LABELS))}

    for art in arten:
        start = time.time()
        M = pd.read_parquet(DATA / f"features_{art}.parquet")
        features = merkmal_liste(art)
        assert features == [c for c in M.columns if c in features], "Reihenfolge der Merkmale passt nicht zur Tabelle"

        pruefung = kontrolle_nb06(art, M, features)

        modell = trainiere(M, features)                                   # alle Jahre, gemessenes Wetter
        datei = MODELLE / f"{art}.json"
        modell.save_model(datei)

        # Gespeichertes Modell neu laden und prüfen, dass es dasselbe vorhersagt
        geladen = XGBClassifier()
        geladen.load_model(datei)
        stichprobe = M[features].tail(500)
        assert np.allclose(geladen.predict_proba(stichprobe), modell.predict_proba(stichprobe)), "geladenes Modell weicht ab"

        info[art] = {"datei": datei.name, "merkmale": features, "train_zeilen": len(M),
                     "train_jahre": [int(M["year"].min()), int(M["year"].max())],
                     "stationen": sorted(M["station"].unique().tolist())}
        print(f"  {art:8s} gespeichert ({len(M)} Zeilen, {M['year'].min()}–{M['year'].max()}); Kontrolle: {pruefung} "
              f"({time.time() - start:.0f} s)")

    info_datei.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Fertig. Modelle in {MODELLE}")
