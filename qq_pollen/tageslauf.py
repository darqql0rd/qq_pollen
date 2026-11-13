"""Täglicher Lauf: Belastungsstufe für heute, 7 Pollenarten, 15 Stationen.

Am Morgen von Tag D (am besten ab 9 Uhr):
  1. Laufende Daten von MeteoSchweiz laden (src/laufend.py): Pollen bis gestern (gestern aus Stundenwerten),
     Wetter bis gestern.
  2. Wetterprognose für heute von Open-Meteo (src/prognose.py), wie im Training: Lauf von gestern (previous_day1).
  3. Merkmale wie im Training (src/features.py), mit den gespeicherten Medianwerten.
  4. Gespeicherte Modelle (modelle/, aus modelle_trainieren.py) -> Stufe und Wahrscheinlichkeit für stark+.
  Ergebnis: vorhersagen/<datum>.csv und eine Übersicht im Terminal.

Aufruf im Ordner qq_pollen:
    ..\\.venv\\Scripts\\python.exe tageslauf.py                         heute (lädt aktuelle Daten)
    ..\\.venv\\Scripts\\python.exe tageslauf.py --saison-ignorieren     auch Arten ausserhalb ihrer Saison (zum Testen)
    ..\\.venv\\Scripts\\python.exe tageslauf.py --datum 2026-04-15      Rückblick: nur gespeicherte Daten und archivierte
                                                                      Prognose, mit Vergleich zur Messung
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from xgboost import XGBClassifier

from src.config import POLLEN, SEASON, LABELS
from src.features import WETTER, baue_kalender, merkmal_liste
from src.laufend import STATIONS, lade_laufend, mit_gdd, zusammenfuehren
from src.prognose import hole_prognose_tag

sys.stdout.reconfigure(encoding="utf-8")

ORDNER = Path(__file__).resolve().parent
DATA = ORDNER / "data"
MODELLE = ORDNER / "modelle"
VORHERSAGEN = ORDNER / "vorhersagen"
STARK = 3   # Klassencode ab «stark»


def lade_modelle() -> dict:
    info = json.loads((MODELLE / "info.json").read_text(encoding="utf-8"))
    modelle = {}
    for art in POLLEN:
        if art in info:
            m = XGBClassifier()
            m.load_model(MODELLE / info[art]["datei"])
            modelle[art] = (m, info[art]["merkmale"])
    return modelle


def eingaben_rueckblick(tag: pd.Timestamp):
    """Stand am Morgen von 'tag' aus den gespeicherten Daten (Notebooks 01/01b)."""
    wetter = pd.read_parquet(DATA / "processed/wetter_daily.parquet", columns=["station", "date", *WETTER, "gdd_cum"])
    pollen = pd.read_parquet(DATA / "processed/pollen_wetter_daily.parquet", columns=["station", "date", *POLLEN])
    prognose = pd.read_parquet(DATA / "processed/prognose_daily.parquet")
    if not (prognose["date"] == tag).any():
        sys.exit(f"Keine archivierte Prognose für {tag.date()} (vorhanden: {prognose['date'].min().date()} "
                 f"bis {prognose['date'].max().date()})")
    gemessen = pollen[pollen["date"] == tag].set_index("station")
    return (wetter[wetter["date"] < tag], pollen[pollen["date"] < tag], prognose[prognose["date"] == tag],
            gemessen, None)


def eingaben_live(tag: pd.Timestamp, min_stunden: int):
    """Gespeicherte Reihen + laufende Daten von MeteoSchweiz + Prognose für heute von Open-Meteo."""
    print("Lade laufende Daten von MeteoSchweiz ...")
    lauf = lade_laufend(tag, DATA / "raw/laufend" / tag.date().isoformat(), min_stunden=min_stunden)
    wetter_alt = pd.read_parquet(DATA / "processed/wetter_daily.parquet", columns=["station", "date", *WETTER])
    pollen_alt = pd.read_parquet(DATA / "processed/pollen_wetter_daily.parquet", columns=["station", "date", *POLLEN])
    wetter = mit_gdd(zusammenfuehren(wetter_alt, lauf["wetter"], WETTER))
    pollen = zusammenfuehren(pollen_alt, lauf["pollen"], POLLEN)

    print("Lade Wetterprognose für heute von Open-Meteo ...")
    meta_w = pd.read_csv(DATA / "raw/meta/ogd-smn_meta_stations.csv", sep=";", encoding="latin-1").set_index("station_abbr")
    zeilen, protokoll = [], lauf["protokoll"]
    for p, w in STATIONS.items():
        s = meta_w.loc[w.upper()]
        werte, anteil_neu = hole_prognose_tag(s["station_coordinates_wgs84_lat"], s["station_coordinates_wgs84_lon"],
                                              s["station_height_masl"], tag)
        zeilen.append({"station": p.upper(), "date": tag, **werte.to_dict()})
        protokoll.loc[p.upper(), "prognose_anteil_neuester_lauf"] = round(anteil_neu, 2)
    prognose = pd.DataFrame(zeilen)
    return wetter[wetter["date"] < tag], pollen[pollen["date"] < tag], prognose, None, protokoll


def vorhersage(tag, wetter, pollen, prognose, modelle, saison_ignorieren: bool) -> pd.DataFrame:
    meta = pd.read_csv(DATA / "raw/meta/ogd-pollen_meta_stations.csv", sep=";", encoding="latin-1")
    zeilen = []
    for art, (modell, merkmale) in modelle.items():
        if tag.month not in SEASON[art] and not saison_ignorieren:
            continue
        med = pd.read_parquet(DATA / f"processed/medianwerte_{art}.parquet")
        kal = baue_kalender(wetter, pollen[["station", "date", art]], art, meta, med, prognose=prognose, bis=tag)
        X = kal[kal["date"] == tag].set_index("station")[merkmale]
        vollstaendig = X.notna().all(axis=1)
        proba = modell.predict_proba(X[vollstaendig]) if vollstaendig.any() else np.empty((0, len(LABELS)))
        p = pd.DataFrame(proba, index=X.index[vollstaendig])
        for station in X.index:
            z = {"datum": tag.date(), "art": art, "station": station,
                 "in_saison": tag.month in SEASON[art]}
            if station in p.index:
                k = int(p.loc[station].to_numpy().argmax())
                z.update(stufe=LABELS[k], klasse=k, p_stufe=round(float(p.loc[station, k]), 3),
                         p_stark_plus=round(float(p.loc[station, STARK:].sum()), 3))
            else:
                fehlt = X.columns[X.loc[station].isna()].tolist()
                z.update(stufe=None, hinweis="fehlende Merkmale: " + ", ".join(fehlt[:4]) + (" ..." if len(fehlt) > 4 else ""))
            zeilen.append(z)
    return pd.DataFrame(zeilen)


def main():
    ap = argparse.ArgumentParser(description="Pollen-Vorhersage für heute")
    ap.add_argument("--datum", help="Rückblick für ein vergangenes Datum (JJJJ-MM-TT), nur gespeicherte Daten")
    ap.add_argument("--saison-ignorieren", action="store_true", help="auch Arten ausserhalb ihrer Saison vorhersagen")
    ap.add_argument("--min-stunden", type=int, default=24, help="Stundenwerte für die Pollen von gestern (Standard 24)")
    a = ap.parse_args()

    rueckblick = a.datum is not None
    tag = pd.Timestamp(a.datum if rueckblick else date.today()).normalize()
    print(f"Vorhersage für {tag.date()} ({'Rückblick, gespeicherte Daten' if rueckblick else 'live'})")
    modelle = lade_modelle()
    if rueckblick:
        wetter, pollen, prognose, gemessen, protokoll = eingaben_rueckblick(tag)
    else:
        wetter, pollen, prognose, gemessen, protokoll = eingaben_live(tag, a.min_stunden)

    if protokoll is not None:
        print("\nDaten pro Station:")
        print(protokoll.to_string())

    erg = vorhersage(tag, wetter, pollen, prognose, modelle, a.saison_ignorieren)
    if erg.empty:
        print(f"\nKeine Pollenart hat im Monat {tag.month} Saison. Zum Testen: --saison-ignorieren")
        return

    if gemessen is not None:   # Rückblick: Vergleich mit der Messung
        from src.config import THRESHOLDS, to_class
        def gemessene_stufe(z):
            if z["station"] not in gemessen.index or pd.isna(gemessen.loc[z["station"], z["art"]]):
                return None
            return str(to_class(pd.Series([gemessen.loc[z["station"], z["art"]]]), THRESHOLDS[z["art"]]).iloc[0])
        erg["gemessen"] = erg.apply(gemessene_stufe, axis=1)

    VORHERSAGEN.mkdir(exist_ok=True)
    datei = VORHERSAGEN / f"{tag.date()}{'_rueckblick' if rueckblick else ''}.csv"
    erg.to_csv(datei, index=False)

    anzeige = erg.assign(text=lambda d: np.where(d["stufe"].notna(),
                                                  d["stufe"].fillna("") + " (" + (d["p_stark_plus"] * 100).round(0).astype("Int64").astype(str) + "% stark+)",
                                                  "–"))
    print("\nStufe (Wahrscheinlichkeit für stark oder sehr stark):")
    print(anzeige.pivot(index="station", columns="art", values="text")[[x for x in POLLEN if x in set(erg["art"])]].to_string())
    if "gemessen" in erg:
        v = erg.dropna(subset=["stufe", "gemessen"])
        print(f"\nRückblick: Stufe richtig an {(v['stufe'] == v['gemessen']).sum()} von {len(v)} Station-Art-Paaren")
        print(v.pivot(index="station", columns="art", values="gemessen").to_string())
    if erg["stufe"].isna().any():
        print("\nOhne Vorhersage:")
        print(erg.loc[erg["stufe"].isna(), ["art", "station", "hinweis"]].to_string(index=False))
    print(f"\nGespeichert: {datei}")


if __name__ == "__main__":
    main()
