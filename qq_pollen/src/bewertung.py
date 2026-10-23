"""Einheitliche Bewertung für alle Modelle ab dem Prognose-Umbau (Notebook 05).

Einbinden im Notebook (Arbeitsordner = notebooks/):
    import sys; sys.path.append("..")
    from src.bewertung import bewerte
"""
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

STARK = 3   # Klassencode ab «stark» (0 keine, 1 schwach, 2 mässig, 3 stark, 4 sehr stark)


def _kennzahlen(wahr: pd.Series, pred: pd.Series) -> dict:
    hoch, warnung = wahr >= STARK, pred >= STARK
    return {
        "n": len(wahr),
        # F1 macro mittelt über die Stufen, die in wahr oder pred vorkommen (sklearn-Standard)
        "f1_macro": f1_score(wahr, pred, average="macro"),
        # Anteil der starken Tage, die als stark oder sehr stark vorhergesagt wurden
        "recall_stark+": (pred[hoch] >= STARK).mean() if hoch.any() else np.nan,
        # Anteil der Warnungen (stark oder sehr stark vorhergesagt), die stimmen
        "precision_stark+": (wahr[warnung] >= STARK).mean() if warnung.any() else np.nan,
    }


def bewerte(y_true, y_pred, station) -> pd.DataFrame:
    """Kennzahlen gesamt und pro Station.

    Rückgabe: Tabelle mit der Zeile «gesamt» und einer Zeile pro Station,
    Spalten n, f1_macro, recall_stark+, precision_stark+.
    """
    d = pd.DataFrame({"wahr": np.asarray(y_true, dtype=int),
                      "pred": np.asarray(y_pred, dtype=int),
                      "station": np.asarray(station)})
    zeilen = {"gesamt": _kennzahlen(d["wahr"], d["pred"])}
    for s, g in d.groupby("station"):
        zeilen[s] = _kennzahlen(g["wahr"], g["pred"])
    return pd.DataFrame(zeilen).T.astype({"n": int})
