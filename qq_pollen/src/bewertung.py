"""Einheitliche Bewertung für alle Modelle ab dem Prognose-Umbau (Notebook 05).

Einbinden im Notebook (Arbeitsordner = notebooks/):
    import sys; sys.path.append("..")
    from src.bewertung import bewerte, MIN_TAGE

Regel für fast leere Stufen (festgelegt 02.11.2026, vor der Freigabe weiterer Tests):
    Im F1 macro zählen nur Stufen mit mindestens MIN_TAGE echten Tagen.
    - Gezählt werden die echten Tage (y_true), nicht die vorhergesagten.
      Modell und Persistenz bekommen damit dieselben Stufen.
    - Die Zeilen bleiben drin: Recall/Precision stark+ und die Konfusionsmatrix
      verwenden weiterhin alle Tage.
    - Bleiben weniger als MIN_STUFEN Stufen übrig, gibt es keine Aussage (NaN).
    - Begründung N = 20: Bei 5 Stufen verschiebt ein einzelner Tag in einer Stufe
      mit n Tagen den F1 macro um etwa 1/(5n), bei n = 20 also um ~0.01
      (gleiche Schwelle wie die Übernahmeregel in Notebook 05).
    - Gilt für Tests, die ab dem 02.11.2026 freigegeben werden. Birke und Gräser
      bleiben beim bisherigen Kriterium (f1_macro), ihre Tests sind schon gerechnet.
    - Pro Station wird die Regel mit den Tagen der Station angewendet; dort nur
      berichten, nicht als Kriterium verwenden.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

STARK = 3   # Klassencode ab «stark» (0 keine, 1 schwach, 2 mässig, 3 stark, 4 sehr stark)

MIN_TAGE = 20     # Stufen mit weniger echten Tagen zählen nicht im F1 macro
MIN_STUFEN = 3    # weniger übrige Stufen -> keine Aussage


def gueltige_stufen(wahr, min_tage: int = MIN_TAGE) -> list:
    """Stufen, die in wahr an mindestens min_tage Tagen vorkommen."""
    anzahl = pd.Series(np.asarray(wahr, dtype=int)).value_counts()
    return sorted(int(k) for k in anzahl[anzahl >= min_tage].index)


def f1_macro_regel(wahr, pred, min_tage: int = MIN_TAGE, min_stufen: int = MIN_STUFEN) -> float:
    """F1 macro nur über die Stufen mit mindestens min_tage echten Tagen (NaN bei zu wenigen Stufen)."""
    stufen = gueltige_stufen(wahr, min_tage)
    if len(stufen) < min_stufen:
        return np.nan
    return f1_score(wahr, pred, labels=stufen, average="macro", zero_division=0)


def _kennzahlen(wahr: pd.Series, pred: pd.Series, min_tage=None) -> dict:
    hoch, warnung = wahr >= STARK, pred >= STARK
    k = {
        "n": len(wahr),
        # F1 macro mittelt über die Stufen, die in wahr oder pred vorkommen (sklearn-Standard)
        "f1_macro": f1_score(wahr, pred, average="macro"),
        # Anteil der starken Tage, die als stark oder sehr stark vorhergesagt wurden
        "recall_stark+": (pred[hoch] >= STARK).mean() if hoch.any() else np.nan,
        # Anteil der Warnungen (stark oder sehr stark vorhergesagt), die stimmen
        "precision_stark+": (wahr[warnung] >= STARK).mean() if warnung.any() else np.nan,
    }
    if min_tage is not None:
        k[f"f1_macro_n{min_tage}"] = f1_macro_regel(wahr, pred, min_tage)
        k[f"stufen_n{min_tage}"] = ",".join(
            map(str, gueltige_stufen(wahr, min_tage))) or np.nan  # leer -> NaN, wie nach dem Einlesen der CSV
    return k


def bewerte(y_true, y_pred, station, min_tage=None) -> pd.DataFrame:
    """Kennzahlen gesamt und pro Station.

    Rückgabe: Tabelle mit der Zeile «gesamt» und einer Zeile pro Station,
    Spalten n, f1_macro, recall_stark+, precision_stark+.
    Mit min_tage (z. B. MIN_TAGE) zusätzlich f1_macro_n<min_tage> und
    stufen_n<min_tage> (welche Stufen gezählt wurden). Ohne min_tage ist die
    Ausgabe genau wie bisher, damit eingefrorene Ergebnisse gleich bleiben.
    """
    d = pd.DataFrame({"wahr": np.asarray(y_true, dtype=int),
                      "pred": np.asarray(y_pred, dtype=int),
                      "station": np.asarray(station)})
    zeilen = {"gesamt": _kennzahlen(d["wahr"], d["pred"], min_tage)}
    for s, g in d.groupby("station"):
        zeilen[s] = _kennzahlen(g["wahr"], g["pred"], min_tage)
    return pd.DataFrame(zeilen).T.astype({"n": int})
