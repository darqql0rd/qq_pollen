"""Laufende Daten von MeteoSchweiz für den täglichen Lauf (Regeln aus Notebook 08).

- Pollen bis vorgestern: Tageswerte aus `d_recent` (wird nachts um ~03 UTC aktualisiert).
- Pollen gestern (und fehlende Tage der letzten 10 Tage): Mittel der 24 Stundenwerte aus `h_recent` + `h_now`.
  Gestern braucht alle 24 Stunden (min_stunden). Ältere Tage dürfen aus mind. 12 Stunden geschätzt werden
  (Messlücke bei MeteoSchweiz, z. B. Genf 11.11.2026 mit 16/24 Stunden); sie sind im Protokoll markiert.
  Zeitstempel = Ende der Stunde; Tageswert von Tag D = Stunden mit Zeitstempel D 07:00 bis D+1 06:00 UTC.
- Wetter bis gestern: Tageswerte aus `d_recent`. gdd/gdd_cum wie in Notebook 01.

Einbinden (Arbeitsordner = qq_pollen):
    from src.laufend import lade_laufend
"""
from pathlib import Path

import numpy as np
import pandas as pd
import requests

POLLEN_URL = "https://data.geo.admin.ch/ch.meteoschweiz.ogd-pollen"
SMN_URL = "https://data.geo.admin.ch/ch.meteoschweiz.ogd-smn"

# Pollenstation -> nächstgelegene Wetterstation (wie Notebook 01)
STATIONS = {
    "pbe": "ber", "pbs": "bas", "pbu": "vad", "pcf": "cdf", "pds": "dav",
    "pge": "gve", "plo": "otl", "pls": "puy", "plu": "lug", "plz": "luz",
    "pmu": "gut", "pne": "neu", "ppy": "pay", "psn": "sio", "pzh": "sma",
}
POLLEN_COLS = {"kaalnud0": "erle", "kacoryd0": "hasel", "kabetud0": "birke", "kafraxd0": "esche",
               "kafagud0": "buche", "kaquerd0": "eiche", "khpoacd0": "graeser"}
WETTER_COLS = {"tre200d0": "temp_mittel", "tre200dx": "temp_max", "tre200dn": "temp_min",
               "rre150d0": "niederschlag", "ure200d0": "feuchte", "sre000d0": "sonne_min",
               "gre000d0": "strahlung", "fkl010d0": "wind", "dkl010d0": "windrichtung"}
BASE_T = 5.0     # wie Notebook 01
NACHTRAGEN_TAGE = 10   # fehlende Pollen-Tageswerte der letzten 10 Tage aus Stundenwerten ergänzen
MIN_STUNDEN_AELTER = 12   # ältere Tage (vorgestern und früher): Schätzung aus mind. 12 Stundenwerten, als "geschätzt" markiert


def lade(url: str, ordner: Path) -> Path | None:
    """Datei herunterladen (immer neu). Fehlende Dateien: der Server antwortet mit 403 oder 404 -> None."""
    r = requests.get(url, timeout=120)
    if r.status_code in (403, 404):
        return None
    r.raise_for_status()
    ordner.mkdir(parents=True, exist_ok=True)
    datei = ordner / url.rsplit("/", 1)[-1]
    datei.write_bytes(r.content)
    return datei


def lies_ogd(datei: Path, cols: dict) -> pd.DataFrame:
    """Wie read_ogd in Notebook 01; zusätzlich Spalte 'zeit' mit vollem Zeitstempel."""
    keep = {"station_abbr", "reference_timestamp", *cols}
    df = pd.read_csv(datei, sep=";", encoding="latin-1", usecols=lambda c: c in keep)
    df["zeit"] = pd.to_datetime(df["reference_timestamp"], format="%d.%m.%Y %H:%M")
    df["date"] = df["zeit"].dt.normalize()
    return df[["station_abbr", "date", "zeit", *[c for c in cols if c in df]]].rename(columns=cols)


def pollen_aus_stunden(h: pd.DataFrame, tag: pd.Timestamp, arten) -> tuple[pd.Series, int]:
    """Tageswert (6–6 UTC) aus Stundenwerten; Zeitstempel = Ende der Stunde. Rückgabe: (Werte je Art, Stunden)."""
    von, bis = tag + pd.Timedelta(hours=7), tag + pd.Timedelta(days=1, hours=6)
    f = h[(h["zeit"] >= von) & (h["zeit"] <= bis)].dropna(subset=list(arten), how="all")
    return f[list(arten)].mean(), len(f)


def lade_laufend(heute: pd.Timestamp, ordner: Path, min_stunden: int = 24) -> dict:
    """Lädt d_recent (Pollen, Wetter) und Stundenwerte; rechnet die Pollen von gestern.

    Rückgabe: dict mit
      pollen: station, date, <arten>   (bis gestern)
      wetter: station, date, Wettergrössen   (bis gestern, ohne gdd)
      protokoll: Tabelle pro Station (Stunden für gestern, letzter Tageswert, Hinweise)
    """
    heute = pd.Timestamp(heute).normalize()
    gestern = heute - pd.Timedelta(days=1)
    arten = list(POLLEN_COLS.values())
    cols_h = {c[:-2] + "h" + c[-1]: a for c, a in POLLEN_COLS.items()}
    pollen, wetter, protokoll = [], [], []
    for p, w in STATIONS.items():
        P = p.upper()
        eintrag = {"station": P}
        # Pollen: Tageswerte bis vorgestern
        d = lade(f"{POLLEN_URL}/{p}/ogd-pollen_{p}_d_recent.csv", ordner)
        dp = lies_ogd(d, POLLEN_COLS) if d else pd.DataFrame(columns=["station_abbr", "date", *arten])
        dp = dp.dropna(subset=[a for a in arten if a in dp], how="all")
        eintrag["pollen_letzter_tageswert"] = dp["date"].max() if len(dp) else pd.NaT
        # Fehlende Tage der letzten NACHTRAGEN_TAGE (immer gestern, manchmal auch ältere) aus Stundenwerten
        tage = pd.date_range(heute - pd.Timedelta(days=NACHTRAGEN_TAGE), gestern, freq="D")
        fehlend = [t for t in tage if t not in set(dp["date"])]
        if fehlend:
            teile = [lade(f"{POLLEN_URL}/{p}/ogd-pollen_{p}_h_{u}.csv", ordner) for u in ("recent", "now")]
            teile = [lies_ogd(t, cols_h) for t in teile if t]
            h = pd.concat(teile).drop_duplicates("zeit", keep="last") if teile else None
            nachgetragen = []
            for t in fehlend:
                if h is not None:
                    werte, stunden = pollen_aus_stunden(h, t, [a for a in arten if a in h])
                else:
                    werte, stunden = pd.Series(dtype=float), 0
                if t == gestern:
                    eintrag["stunden_gestern"] = stunden
                schwelle = min_stunden if t == gestern else min(min_stunden, MIN_STUNDEN_AELTER)
                if stunden >= schwelle:
                    dp = pd.concat([dp, pd.DataFrame([{"station_abbr": P, "date": t, **werte.to_dict()}])],
                                   ignore_index=True)
                    if t != gestern:
                        nachgetragen.append(t.strftime("%d.%m.") + ("" if stunden == 24 else f" (geschätzt, {stunden}/24 Std.)"))
                elif t == gestern:
                    eintrag["hinweis"] = f"Pollen gestern unvollständig ({stunden}/24 Stunden) – keine Vorhersage"
                else:
                    eintrag["hinweis"] = (eintrag.get("hinweis", "") + f" {t:%d.%m.} fehlt ({stunden}/24 Std.)").strip()
            if nachgetragen:
                eintrag["aus_stunden_nachgetragen"] = ", ".join(nachgetragen)
        else:
            eintrag["stunden_gestern"] = "Tageswert"
        if len(dp):
            pollen.append(dp.assign(station=P)[["station", "date", *[a for a in arten if a in dp]]])
        # Wetter: Tageswerte bis gestern
        dw = lade(f"{SMN_URL}/{w}/ogd-smn_{w}_d_recent.csv", ordner)
        if dw:
            ww = lies_ogd(dw, WETTER_COLS).assign(station=P).drop(columns=["station_abbr", "zeit"])
            wetter.append(ww)
            eintrag["wetter_letzter_tag"] = ww.dropna(subset=["temp_mittel"])["date"].max()
            if eintrag["wetter_letzter_tag"] < gestern:
                eintrag["hinweis"] = (eintrag.get("hinweis", "") + " Wetter von gestern fehlt").strip()
        protokoll.append(eintrag)
    pollen = pd.concat(pollen, ignore_index=True) if pollen else pd.DataFrame(columns=["station", "date", *arten])
    wetter = pd.concat(wetter, ignore_index=True) if wetter else pd.DataFrame(columns=["station", "date", *WETTER_COLS.values()])
    pollen["date"] = pd.to_datetime(pollen["date"])
    wetter["date"] = pd.to_datetime(wetter["date"])
    return {"pollen": pollen, "wetter": wetter,
            "protokoll": pd.DataFrame(protokoll).set_index("station")}


def mit_gdd(wetter: pd.DataFrame) -> pd.DataFrame:
    """gdd und gdd_cum wie Notebook 01 (Summe pro Station und Kalenderjahr, gerundet auf 0.1)."""
    w = wetter.sort_values(["station", "date"]).copy()
    w["gdd"] = (w["temp_mittel"] - BASE_T).clip(lower=0).fillna(0)
    w["gdd_cum"] = w.groupby(["station", w["date"].dt.year])["gdd"].cumsum().round(1)
    return w


def zusammenfuehren(alt: pd.DataFrame, neu: pd.DataFrame, spalten) -> pd.DataFrame:
    """Gespeicherte Reihe (Notebook 01) mit laufenden Daten ergänzen; bei gleichen Tagen gewinnt 'neu'."""
    spalten = [c for c in spalten if c in alt.columns or c in neu.columns]
    return (pd.concat([alt[["station", "date", *[c for c in spalten if c in alt]]],
                       neu[["station", "date", *[c for c in spalten if c in neu]]]], ignore_index=True)
              .drop_duplicates(["station", "date"], keep="last")
              .sort_values(["station", "date"]).reset_index(drop=True))
