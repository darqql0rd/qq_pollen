"""Merkmale (Features) bauen – dieselbe Logik wie Notebook 03, als Funktionen.

Wird von Notebook 03 (Trainingstabellen) und vom täglichen Lauf (eine Vorhersage für heute) verwendet,
damit beide garantiert dieselben Merkmale rechnen.

Einbinden (Arbeitsordner = notebooks/):
    import sys; sys.path.append("..")
    from src.features import baue_kalender, trainings_tabelle, merkmal_liste

Ablauf:
    med = medianwerte(roh_kalender(wetter, pollen, art))     # nur einmal, aus den Trainingsjahren
    kal = baue_kalender(wetter, pollen, art, meta, med, prognose=None oder Tabelle, bis=None oder Datum)
    tab = trainings_tabelle(kal, art)                         # wie features_<art>.parquet
    heute = kal.loc[kal["date"] == datum, merkmal_liste(art)] # im täglichen Lauf
"""
import numpy as np
import pandas as pd

from src.config import SEASON, THRESHOLDS, to_class

HORIZONT = 1          # 1 = Pollenwerte bis gestern bekannt (Vorhersage für heute)
LAGS = [1, 2, 3]
TRAIN_BIS = 2024      # Medianwerte und Split: Training bis und mit 2024
VALID_JAHRE = [2025]  # alles danach ist Test
# Windrichtung weggelassen (laut EDA kein Zusammenhang)
WETTER = ["temp_mittel", "temp_max", "temp_min", "niederschlag", "feuchte", "sonne_min", "strahlung", "wind"]
NICHT_MERKMALE = ["station", "date", "year", "split", "baseline_klasse", "ziel_wert", "ziel_log", "ziel_stufe", "ziel_klasse"]


def merkmal_liste(art: str) -> list:
    """Die 51 Merkmale in der Reihenfolge der Feature-Tabellen."""
    return (["doy_sin", "doy_cos", "gdd_cum"] + WETTER
            + [f"{c}_lag{k}" for c in WETTER for k in LAGS] + [f"{c}_m7" for c in WETTER]
            + [f"{art}_lag{k}" for k in LAGS] + [f"{art}_m7"]
            + ["hoehe", "lat", "lon", "automatisch"])


def roh_kalender(wetter: pd.DataFrame, pollen: pd.DataFrame, art: str, bis=None) -> pd.DataFrame:
    """Lückenloser Tageskalender pro Station (NB 03, Abschnitt 1).

    wetter: station, date, WETTER, gdd_cum (volle Tagesreihe)
    pollen: station, date, <art>
    bis:    letzter Kalendertag. Standard: letzte Pollenmessung der Station. Im täglichen Lauf = heute
            (dann hat der letzte Tag weder Wetter- noch Pollenmessung).
    Spalte _ohne_wettermessung markiert Tage nach der letzten Wettermessung der Station.
    """
    beginn = pollen.groupby("station")["date"].min() - pd.Timedelta(days=30)
    ende = pollen.groupby("station")["date"].max()
    teile = []
    for station, g in wetter.groupby("station"):
        if station not in beginn.index:
            continue
        letzter = ende[station] if bis is None else max(ende[station], pd.Timestamp(bis))
        letzte_messung = g["date"].max()
        tage = pd.date_range(beginn[station], letzter, freq="D")
        g = g.set_index("date").reindex(tage).rename_axis("date").reset_index()
        g["station"] = station
        g["_ohne_wettermessung"] = g["date"] > letzte_messung
        teile.append(g)
    return (pd.concat(teile, ignore_index=True)
              .merge(pollen[["station", "date", art]], on=["station", "date"], how="left")
              .sort_values(["station", "date"]).reset_index(drop=True))


def medianwerte(kal: pd.DataFrame, train_bis: int = TRAIN_BIS) -> pd.DataFrame:
    """Median je Station und Monat (und Reserve je Monat) aus den Trainingsjahren (NB 03, Abschnitt 2).

    Rückgabe: Tabelle mit Spalten station, monat, <WETTER> (station = "*" für die Reserve je Monat).
    Im täglichen Lauf aus einer Datei laden, nicht neu berechnen.
    """
    t = kal[kal["date"].dt.year <= train_bis]
    monat = t["date"].dt.month.rename("monat")
    je_station = t[WETTER].groupby([t["station"], monat]).median().reset_index()
    je_monat = t[WETTER].groupby(monat).median().reset_index().assign(station="*")
    return pd.concat([je_station, je_monat], ignore_index=True)[["station", "monat", *WETTER]]


def fuelle_wetter(kal: pd.DataFrame, med: pd.DataFrame) -> pd.DataFrame:
    """Fehlende Wetterwerte: Median Station/Monat, sonst Median Monat (NB 03, Abschnitt 2)."""
    kal = kal.copy()
    monat = kal["date"].dt.month.rename("monat")
    schluessel = pd.DataFrame({"station": kal["station"].to_numpy(), "monat": monat.to_numpy()})
    je_station = schluessel.merge(med[med["station"] != "*"], on=["station", "monat"], how="left")
    je_monat = schluessel[["monat"]].merge(med[med["station"] == "*"].drop(columns="station"), on="monat", how="left")
    for col in WETTER:
        kal[col] = kal[col].fillna(pd.Series(je_station[col].to_numpy(), index=kal.index)) \
                           .fillna(pd.Series(je_monat[col].to_numpy(), index=kal.index))
    return kal


def baue_kalender(wetter: pd.DataFrame, pollen: pd.DataFrame, art: str, meta: pd.DataFrame,
                  med: pd.DataFrame, prognose: pd.DataFrame | None = None, bis=None) -> pd.DataFrame:
    """Kalender mit allen Merkmalen und Zielspalten (NB 03, Abschnitte 1–4, ohne Zeilenauswahl).

    meta:     ogd-pollen_meta_stations.csv (wie in NB 03 gelesen)
    med:      Ergebnis von medianwerte()
    prognose: None = Wetter am Zieltag gemessen. Sonst Tabelle station, date, WETTER mit der Prognose für den
              Zieltag; ersetzt dann die 8 Wetterwerte des Zieltags (Vortage bleiben gemessen).
    """
    kal = fuelle_wetter(roh_kalender(wetter, pollen, art, bis), med)

    # Zeit
    kal["year"] = kal["date"].dt.year
    kal["month"] = kal["date"].dt.month
    doy = kal["date"].dt.dayofyear
    kal["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    kal["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)

    # Wetter der Vortage
    grp = kal.groupby("station")
    teile = [kal]
    for k in LAGS:
        teile.append(grp[WETTER].shift(k).add_suffix(f"_lag{k}"))
    m7 = grp[WETTER].shift(1).groupby(kal["station"]).rolling(7, min_periods=4).mean()
    teile.append(m7.reset_index(level=0, drop=True).add_suffix("_m7"))
    kal = pd.concat(teile, axis=1)

    # Pollen der Vortage
    grp = kal.groupby("station")
    for k in LAGS:
        kal[f"{art}_lag{k}"] = grp[art].shift(HORIZONT + k - 1)
    m7 = grp[art].shift(HORIZONT).groupby(kal["station"]).rolling(7, min_periods=4).mean()
    kal[f"{art}_m7"] = m7.reset_index(level=0, drop=True)

    # Station und Messmethode
    m = meta.rename(columns={"station_abbr": "station", "station_height_masl": "hoehe",
                             "station_coordinates_wgs84_lat": "lat", "station_coordinates_wgs84_lon": "lon"})
    kal = kal.merge(m[["station", "hoehe", "lat", "lon"]], on="station", how="left")
    kal["automatisch"] = (kal["year"] >= 2023).astype(int)

    # Wetter am Zieltag: Prognose statt Messung
    if prognose is not None:
        gdd_gestern = kal["gdd_cum"] - (kal["temp_mittel"] - 5).clip(lower=0)            # wie NB 03
        # Tage ohne Wettermessung (täglicher Lauf): Stand von gestern direkt, am 1. Januar 0
        gestern_direkt = kal.groupby("station")["gdd_cum"].shift(1).where(kal["date"].dt.dayofyear != 1, 0.0)
        kal["gdd_cum_gestern"] = gdd_gestern.where(~kal["_ohne_wettermessung"], gestern_direkt)
        kal = kal.drop(columns=WETTER).merge(prognose[["station", "date", *WETTER]], on=["station", "date"], how="left")
        kal["gdd_cum"] = kal.pop("gdd_cum_gestern") + (kal["temp_mittel"] - 5).clip(lower=0)

    # Ziel und Persistenz
    kal["ziel_wert"] = kal[art]
    kal["ziel_log"] = np.log1p(kal[art])
    kal["ziel_stufe"] = to_class(kal[art], THRESHOLDS[art])
    kal["ziel_klasse"] = kal["ziel_stufe"].cat.codes
    kal["baseline_klasse"] = to_class(kal[f"{art}_lag1"], THRESHOLDS[art]).cat.codes
    return kal


def trainings_tabelle(kal: pd.DataFrame, art: str) -> pd.DataFrame:
    """Zeilenauswahl und Split wie NB 03 (Abschnitte 4–5, 7): Saison, Zielwert vorhanden, alle Merkmale vorhanden."""
    merkmale = merkmal_liste(art)
    saison = kal[kal["month"].isin(SEASON[art])]
    feat = saison.dropna(subset=["ziel_wert"]).dropna(subset=merkmale).copy()
    feat["split"] = np.select([feat["year"] <= TRAIN_BIS, feat["year"].isin(VALID_JAHRE)], ["train", "valid"], default="test")
    spalten = ["station", "date", "year", "split"] + merkmale + ["baseline_klasse", "ziel_wert", "ziel_log", "ziel_stufe", "ziel_klasse"]
    return feat[spalten].reset_index(drop=True)
