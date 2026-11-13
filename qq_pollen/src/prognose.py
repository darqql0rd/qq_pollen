"""Wetterprognosen von Open-Meteo: stündlich -> Tageswerte wie MeteoSchweiz (Logik aus Notebook 01b).

Einbinden (Arbeitsordner = qq_pollen):
    from src.prognose import tageswerte, hole_prognose_tag
"""
import numpy as np
import pandas as pd
import requests

GROESSEN = ["temp_mittel", "temp_max", "temp_min", "niederschlag", "feuchte", "sonne_min", "strahlung", "wind"]
VARIABLEN = ["temperature_2m", "relative_humidity_2m", "precipitation", "sunshine_duration",
             "shortwave_radiation", "wind_speed_10m"]
MODELL = "icon_seamless"
URL_PREVIOUS_RUNS = "https://previous-runs-api.open-meteo.com/v1/forecast"


def tageswerte(h: pd.DataFrame) -> pd.DataFrame:
    """Stundenwerte (Spalte time + VARIABLEN) -> Tageswerte GROESSEN, Index date. Identisch mit NB 01b.

    Open-Meteo: Zeitstempel = Ende der Stunde. Tag 0–24 UTC, Niederschlag 6 UTC bis 6 UTC Folgetag.
    Unvollständige Tage (< 24 Stunden) werden NaN.
    """
    beginn = h["time"] - pd.Timedelta(hours=1)
    tag = beginn.dt.floor("D")
    tag_regen = (beginn - pd.Timedelta(hours=6)).dt.floor("D")
    g = h.groupby(tag)
    d = pd.DataFrame({
        "temp_mittel": g["temperature_2m"].mean(),
        "temp_max": g["temperature_2m"].max(),
        "temp_min": g["temperature_2m"].min(),
        "feuchte": g["relative_humidity_2m"].mean(),
        "sonne_min": g["sunshine_duration"].sum(min_count=1) / 60,   # Sekunden -> Minuten
        "strahlung": g["shortwave_radiation"].mean(),
        "wind": g["wind_speed_10m"].mean(),
        "stunden": g["temperature_2m"].count(),
    })
    d["niederschlag"] = h.groupby(tag_regen)["precipitation"].sum(min_count=1)
    d["stunden_regen"] = h.groupby(tag_regen)["precipitation"].count()
    d.loc[d["stunden"] < 24, GROESSEN] = np.nan
    d.loc[d["stunden_regen"] < 24, "niederschlag"] = np.nan
    return d[GROESSEN].rename_axis("date")


def hole_prognose_tag(lat: float, lon: float, hoehe: float, tag: pd.Timestamp, modell: str = MODELL) -> tuple:
    """Prognose für einen Tag von der Previous-Runs-API, möglichst wie im Training.

    Im Training: Prognose von 1 Tag vorher (`*_previous_day1`). Für heute ist das der Lauf von gestern.
    Fehlt eine Stunde in previous_day1 (z. B. Niederschlag bis 6 UTC morgen), wird der neueste Lauf
    (Variable ohne Endung) genommen. Rückgabe: (Tageswerte für `tag` als Series, Anteil Stunden aus dem neuesten Lauf).
    """
    tag = pd.Timestamp(tag).normalize()
    params = dict(latitude=lat, longitude=lon, elevation=hoehe, models=modell, timezone="GMT", wind_speed_unit="ms",
                  start_date=(tag - pd.Timedelta(days=1)).date().isoformat(),
                  end_date=(tag + pd.Timedelta(days=1)).date().isoformat(),
                  hourly=",".join(VARIABLEN + [f"{v}_previous_day1" for v in VARIABLEN]))
    r = requests.get(URL_PREVIOUS_RUNS, params=params, timeout=120)
    r.raise_for_status()
    roh = pd.DataFrame(r.json()["hourly"])
    h = pd.DataFrame({"time": pd.to_datetime(roh["time"])})
    ersatz = []
    for v in VARIABLEN:
        d1 = roh.get(f"{v}_previous_day1")
        neu = roh.get(v)
        h[v] = (d1 if d1 is not None else neu).astype(float)
        if neu is not None:
            luecke = h[v].isna() & neu.notna()
            ersatz.append(luecke)
            h[v] = h[v].fillna(neu.astype(float))
    t = tageswerte(h)
    anteil_neu = float(pd.concat(ersatz, axis=1).any(axis=1).mean()) if ersatz else 0.0
    return (t.loc[tag] if tag in t.index else pd.Series(np.nan, index=GROESSEN)), anteil_neu
