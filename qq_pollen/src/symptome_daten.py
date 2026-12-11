"""Pollendaten für die Allergie-Einschätzung aus Symptomen (Teil C, Denis).

    from src.symptome_daten import lade_pollen, naechste_station, pollen_von_station

Braucht nur Notebook 01 (data/processed/pollen_wetter_daily.parquet und
data/raw/meta/ogd-pollen_meta_stations.csv).
"""
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import POLLEN

DATA = Path(__file__).resolve().parent.parent / "data"
DATEI_POLLEN = DATA / "processed" / "pollen_wetter_daily.parquet"
DATEI_STATIONEN = DATA / "raw" / "meta" / "ogd-pollen_meta_stations.csv"

RADIUS_KM = 30   # Nachbarregel: Umkreis, in dem die Höhe entscheidet


def lade_pollen(jahre=(2024, 2025, 2026)) -> pd.DataFrame:
    """Tabelle `pollen` im langen Format: station, date, art, wert.

    wert = Tagesmittel Pollen/m³. Nur die gewünschten Jahre und die 7 Arten
    aus `POLLEN`; Tage ohne Messung fehlen (keine NaN-Zeilen).
    """
    if not DATEI_POLLEN.exists():
        raise FileNotFoundError(f"{DATEI_POLLEN} fehlt. Zuerst Notebook 01_daten_laden.ipynb ausführen.")
    if isinstance(jahre, int):
        jahre = [jahre]
    breit = pd.read_parquet(DATEI_POLLEN, columns=["station", "date", *POLLEN])
    breit = breit[breit["date"].dt.year.isin(list(jahre))]
    lang = breit.melt(id_vars=["station", "date"], value_vars=POLLEN, var_name="art", value_name="wert")
    lang = lang.dropna(subset=["wert"])
    lang["station"] = lang["station"].astype(str)
    lang["art"] = lang["art"].astype(str)
    lang["date"] = pd.to_datetime(lang["date"]).dt.normalize()
    return lang.sort_values(["station", "art", "date"]).reset_index(drop=True)[["station", "date", "art", "wert"]]


def stationen() -> pd.DataFrame:
    """Pollenstationen mit Koordinaten (LV95 in km) und Höhe (m ü. M.), Index = Kürzel."""
    m = pd.read_csv(DATEI_STATIONEN, sep=";", encoding="latin-1")
    s = pd.DataFrame({
        "name": m["station_name"].to_numpy(),
        "x_km": m["station_coordinates_lv95_east"].to_numpy() / 1000,
        "y_km": m["station_coordinates_lv95_north"].to_numpy() / 1000,
        "hoehe": m["station_height_masl"].to_numpy(),
    }, index=pd.Index(m["station_abbr"].astype(str), name="station"))
    return s


def distanzen_km(s: pd.DataFrame | None = None) -> pd.DataFrame:
    """Luftlinie in km zwischen allen Stationen (LV95 ist metrisch, daher einfach Pythagoras)."""
    s = stationen() if s is None else s
    dx = s["x_km"].to_numpy()[:, None] - s["x_km"].to_numpy()
    dy = s["y_km"].to_numpy()[:, None] - s["y_km"].to_numpy()
    return pd.DataFrame(np.hypot(dx, dy), index=s.index, columns=s.index)


def naechste_station(station: str, radius_km: float = RADIUS_KM, s: pd.DataFrame | None = None) -> str:
    """Nachbarstation für das Experiment "Nachbarstation".

    Regel: unter allen anderen Stationen im Umkreis von `radius_km` die mit der
    kleinsten Höhendifferenz; gibt es keine im Umkreis, die nächste überhaupt.
    Bei gleicher Höhendifferenz entscheidet die Distanz.
    """
    s = stationen() if s is None else s
    if station not in s.index:
        raise KeyError(f"Unbekannte Station {station!r}. Bekannt: {', '.join(s.index)}")
    d = distanzen_km(s).loc[station].drop(station)
    im_umkreis = d[d <= radius_km]
    if im_umkreis.empty:
        return str(d.idxmin())
    tab = pd.DataFrame({"km": im_umkreis, "hdiff": (s.loc[im_umkreis.index, "hoehe"] - s.loc[station, "hoehe"]).abs()})
    return str(tab.sort_values(["hdiff", "km"]).index[0])


def pollen_von_station(pollen: pd.DataFrame, quelle: str, als: str) -> pd.DataFrame:
    """Pollen der Station `quelle`, umbenannt auf `als`.

    Für das Experiment "Nachbarstation": Der Schätzer sucht die Pollen über die
    Station des Users. So bekommt er die Werte des Nachbarn, ohne dass sein Code
    etwas davon wissen muss.
    """
    teil = pollen[pollen["station"] == quelle].copy()
    teil["station"] = als
    return teil
