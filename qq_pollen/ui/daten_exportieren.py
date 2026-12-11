"""Daten für die App-Oberfläche (ui/index.html) exportieren -> ui/daten.js

Aufruf im Ordner qq_pollen:
    ..\\.venv\\Scripts\\python.exe ui/daten_exportieren.py                     letzter Tag in den Daten
    ..\\.venv\\Scripts\\python.exe ui/daten_exportieren.py --datum 2026-04-20  bestimmter Tag

Stufen: aus vorhersagen/<datum>.csv (tageslauf.py), sonst die gemessene Stufe (als Beispiel markiert).
Tagebuch: ein Beispiel-User (Bern) mit Birkenallergie, Symptome aus echten Pollen + Rauschen; die Einschätzung
rechnet der echte Schätzer (src/symptome_schaetzer.py), sonst der Platzhalter.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))
from src.config import POLLEN, THRESHOLDS, LABELS, SEASON, to_class  # noqa: E402
from src.symptome_daten import lade_pollen, stationen  # noqa: E402

try:
    from src.symptome_schaetzer import schaetze
    SCHAETZER = "symptome_schaetzer"
except ImportError:
    from src.symptome_platzhalter import schaetze
    SCHAETZER = "symptome_platzhalter"

TAGE_VERLAUF = 14
BEISPIEL_STATION = "PBE"
NAMEN = {"hasel": "Hasel", "erle": "Erle", "esche": "Esche", "birke": "Birke",
         "buche": "Buche", "eiche": "Eiche", "graeser": "Gräser"}


def stufen_heute(daten: pd.DataFrame, tag: pd.Timestamp) -> tuple[dict, str]:
    datei = ORDNER / "vorhersagen" / f"{tag.date()}.csv"
    if datei.exists():
        v = pd.read_csv(datei)
        return {(r.station, r.art): (r.klasse if pd.notna(r.stufe) else None,
                                     r.p_stark_plus if pd.notna(r.stufe) else None)
                for r in v.itertuples()}, "vorhersage"
    heute = daten[daten["date"] == tag].set_index("station")
    return {(s, a): (int(to_class(pd.Series([heute.loc[s, a]]), THRESHOLDS[a]).cat.codes[0])
                     if s in heute.index and pd.notna(heute.loc[s, a]) else None, None)
            for s in heute.index for a in POLLEN}, "messung"


def beispiel_tagebuch(pollen: pd.DataFrame, tag: pd.Timestamp, seed: int = 7) -> pd.DataFrame:
    """Ein User in Bern, reagiert auf Birke (stark) und etwas auf Esche. Nur zum Zeigen der Oberfläche."""
    rng = np.random.default_rng(seed)
    p = pollen[(pollen["station"] == BEISPIEL_STATION)].pivot(index="date", columns="art", values="wert")
    p = p.loc[pd.Timestamp(tag.year, 2, 1):tag].fillna(0)
    reiz = 0.55 * np.log1p(p["birke"]) + 0.15 * np.log1p(p["esche"])
    reiz = (reiz + reiz.shift(1).fillna(0)) / 2
    wert = np.clip(np.round(reiz - 0.6 + rng.normal(0, 0.45, len(reiz))), 0, 3).astype(int)
    df = pd.DataFrame({"user_id": 1, "station": BEISPIEL_STATION, "date": p.index, "symptom": wert})
    return df[rng.random(len(df)) > 0.15].reset_index(drop=True)  # ca. 15 % Tage ohne Eintrag


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datum")
    args = ap.parse_args()

    daten = pd.read_parquet(ORDNER / "data/processed/pollen_wetter_daily.parquet", columns=["station", "date", *POLLEN])
    tag = pd.Timestamp(args.datum) if args.datum else daten["date"].max()
    stufen, quelle = stufen_heute(daten, tag)

    st = stationen()
    meta = pd.read_csv(ORDNER / "data/raw/meta/ogd-pollen_meta_stations.csv", sep=";", encoding="latin-1",
                       index_col="station_abbr")
    verlauf = daten[(daten["date"] > tag - pd.Timedelta(days=TAGE_VERLAUF)) & (daten["date"] <= tag)]

    stationen_out = []
    for s in sorted(st.index, key=lambda x: meta.loc[x, "station_name"]):
        v = verlauf[verlauf["station"] == s].set_index("date").reindex(
            pd.date_range(tag - pd.Timedelta(days=TAGE_VERLAUF - 1), tag))
        arten = []
        for a in POLLEN:
            klasse, p_stark = stufen.get((s, a), (None, None))
            werte = v[a]
            arten.append({
                "art": a, "klasse": klasse, "p_stark": None if p_stark is None else round(float(p_stark), 2),
                "werte": [None if pd.isna(x) else round(float(x)) for x in werte],
                "klassen": [None if pd.isna(x) else int(to_class(pd.Series([x]), THRESHOLDS[a]).cat.codes[0])
                            for x in werte],
            })
        stationen_out.append({"id": s, "name": meta.loc[s, "station_name"], "kanton": meta.loc[s, "station_canton"],
                              "hoehe": int(meta.loc[s, "station_height_masl"]), "arten": arten})

    pollen = lade_pollen(jahre=[tag.year - 2, tag.year - 1, tag.year])
    tagebuch = beispiel_tagebuch(pollen, tag)
    ergebnis = schaetze(tagebuch, pollen)
    p_bern = pollen[pollen["station"] == BEISPIEL_STATION].pivot(index="date", columns="art", values="wert")
    p_bern = p_bern.reindex(pd.date_range(tagebuch["date"].min(), tag))

    out = {
        "datum": tag.date().isoformat(),
        "quelle": quelle,
        "labels": LABELS,
        "arten": [{"id": a, "name": NAMEN[a], "saison": SEASON[a], "grenzen": THRESHOLDS[a]} for a in POLLEN],
        "stationen": stationen_out,
        "beispiel": {
            "station": BEISPIEL_STATION,
            "schaetzer": SCHAETZER,
            "tagebuch": {d.date().isoformat(): int(x) for d, x in zip(tagebuch["date"], tagebuch["symptom"])},
            "pollen": {a: [None if pd.isna(x) else round(float(x)) for x in p_bern[a]] for a in POLLEN},
            "pollen_start": p_bern.index[0].date().isoformat(),
            "ergebnis": [{"art": r.art, "effekt": None if pd.isna(r.effekt) else round(float(r.effekt), 3),
                          "p_korr": round(float(r.p_korr), 4), "erkannt": bool(r.erkannt),
                          "gruppe": r.gruppe if isinstance(r.gruppe, str) and r.gruppe else None}
                         for r in ergebnis.itertuples()],
        },
    }
    ziel = Path(__file__).with_name("daten.js")
    ziel.write_text("window.QQ_DATEN = " + json.dumps(out, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"{ziel.name}: {tag.date()} ({quelle}), {len(stationen_out)} Stationen, "
          f"Tagebuch {len(tagebuch)} Tage, Schätzer {SCHAETZER}")
    print(ergebnis[["art", "effekt", "p_korr", "erkannt", "gruppe"]].to_string(index=False))


if __name__ == "__main__":
    main()
