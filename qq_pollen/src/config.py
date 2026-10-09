"""Gemeinsame Einstellungen für alle Notebooks.

Einbinden im Notebook (Arbeitsordner = notebooks/):
    import sys; sys.path.append("..")
    from src.config import POLLEN, SEASON, THRESHOLDS, LABELS, to_class
"""
import numpy as np
import pandas as pd

POLLEN = ["hasel", "erle", "esche", "birke", "buche", "eiche", "graeser"]  # grob in Blühreihenfolge

# Hauptmonate je Pollenart
SEASON = {"hasel": [1, 2, 3], "erle": [1, 2, 3], "esche": [3, 4], "birke": [3, 4, 5],
          "buche": [4, 5], "eiche": [4, 5], "graeser": [5, 6, 7]}

# Offizielle Belastungsstufen MeteoSchweiz, «Belastungsklassen allergener Pollenarten», Stand 10.01.2024.
# Untere Grenze der Stufe: schwach | mässig | stark | sehr stark  (No/m³)
THRESHOLDS = {
    "hasel":   [1, 11, 70, 250],
    "erle":    [1, 11, 70, 250],
    "esche":   [1, 11, 100, 350],
    "birke":   [1, 11, 70, 300],
    "buche":   [1, 50, 130, 400],
    "eiche":   [1, 50, 130, 400],
    "graeser": [1, 20, 50, 150],
}
LABELS = ["keine", "schwach", "mässig", "stark", "sehr stark"]


def to_class(series: pd.Series, bounds: list) -> pd.Series:
    """Konzentration -> Belastungsstufe (geordnete Kategorie mit LABELS)."""
    return pd.cut(series, bins=[-np.inf, *bounds, np.inf], right=False, labels=LABELS)
