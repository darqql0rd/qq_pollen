"""Bewertung der Allergie-Einschätzung aus Symptomen (Teil C, Denis).

    from src.symptome_bewertung import bewerte, messlatte, kalibriere_grenze, erste_tage

- `bewerte(ergebnis, wahrheit)`: Kennzahlen, wie gut der Schätzer die
  simulierte Wahrheit trifft.
- `messlatte(...)`: einfache Vergleichsmethode (Korrelation Symptom gegen
  Pollen je Art, erkannt über einer festen Grenze).
- `erste_tage(...)`: nur die ersten N Eintragstage pro User (Experiment 2).

Offen (Absprache): Regel für Kreuzreaktion (Florian) und Gruppen (Melvin).
Bis dahin gilt: Treffer und Fehlalarme werden STRENG gezählt, die
nachsichtige Variante steht separat daneben.
"""
import numpy as np
import pandas as pd

from src.config import POLLEN

# Kreuzreaktion: echte Allergie (Schlüssel) kann Symptome bei diesen Arten auslösen.
# Vorschlag, mit Florian abzugleichen (muss zu seiner Simulation passen).
KREUZ = {"birke": ["hasel", "erle"]}


# ── Hilfen ──────────────────────────────────────────────────────────────────
def _gruppen_arten(gruppe) -> set:
    """'hasel/erle' -> {'hasel', 'erle'}; leer/NaN -> set()."""
    if not isinstance(gruppe, str) or not gruppe.strip():
        return set()
    return {g.strip() for g in gruppe.split("/") if g.strip()}


def _pruefe_ergebnis(ergebnis: pd.DataFrame) -> pd.DataFrame:
    noetig = {"user_id", "art", "erkannt"}
    fehlt = noetig - set(ergebnis.columns)
    if fehlt:
        raise ValueError(f"ergebnis: Spalten fehlen: {sorted(fehlt)}")
    e = ergebnis.copy()
    if "gruppe" not in e:
        e["gruppe"] = ""
    e["erkannt"] = e["erkannt"].astype(bool)
    falsch = sorted(set(e["art"]) - set(POLLEN))
    if falsch:
        raise ValueError(f"ergebnis: unbekannte Arten {falsch}")
    zeilen = e.groupby("user_id")["art"].agg(["size", "nunique"])
    schief = zeilen[(zeilen["size"] != len(POLLEN)) | (zeilen["nunique"] != len(POLLEN))]
    if len(schief):
        raise ValueError(f"ergebnis: {len(schief)} User ohne genau {len(POLLEN)} Zeilen (eine pro Art), z. B. {list(schief.index[:3])}")
    return e


def _wahre_paare(wahrheit: pd.DataFrame) -> pd.DataFrame:
    """Echte Allergien als (user_id, art, empfindlichkeit) – ohne 'keine'."""
    w = wahrheit[wahrheit["art"] != "keine"]
    spalten = ["user_id", "art"] + (["empfindlichkeit"] if "empfindlichkeit" in w else [])
    return w[spalten].drop_duplicates(["user_id", "art"])


def _anteil(zaehler, nenner) -> float:
    return float(zaehler) / nenner if nenner else float("nan")


# ── Bewertung ───────────────────────────────────────────────────────────────
def bewerte(ergebnis: pd.DataFrame, wahrheit: pd.DataFrame, kreuz: dict | None = None) -> dict:
    """Kennzahlen: wie gut trifft `ergebnis` (Schätzer) die `wahrheit` (Simulator)?

    Rückgabe (dict):
      treffer               Anteil echter Allergien, die erkannt wurden (streng: genau diese Art)
      treffer_mit_gruppe    zusätzlich zählt: Art steckt in der `gruppe` einer erkannten Zeile
      gruppentreffer        nur die Fälle, die allein über die Gruppe getroffen wurden (Anteil)
      fehlalarm_anteil      Anteil erkannter Arten, die keine echte Allergie sind (streng)
      fehlalarm_nachsichtig wie oben, aber Verwechslungen in derselben Gruppe oder per
                            Kreuzreaktion (KREUZ) zählen nicht als Fehlalarm
      nicht_allergiker_alarm Anteil Nicht-Allergiker mit mindestens einer Erkennung
      ganz_richtig          Anteil User, bei denen die erkannten Arten genau den echten entsprechen
      n_user, n_allergien, n_erkannt
      pro_art               DataFrame je Art (Treffer, Fehlalarme, …)
      nach_staerke          DataFrame Treffer je Empfindlichkeits-Drittel (falls vorhanden)
    """
    kreuz = KREUZ if kreuz is None else kreuz
    e = _pruefe_ergebnis(ergebnis)
    wahr = _wahre_paare(wahrheit)
    user = sorted(set(wahrheit["user_id"]))
    fehlen = set(user) - set(e["user_id"])
    if fehlen:
        raise ValueError(f"ergebnis: {len(fehlen)} User aus wahrheit fehlen, z. B. {sorted(fehlen)[:3]}")
    e = e[e["user_id"].isin(user)]

    wahr_set = set(zip(wahr["user_id"], wahr["art"]))
    wahr_je_user = wahr.groupby("user_id")["art"].agg(set).to_dict()
    erk = e[e["erkannt"]]
    erk_je_user = erk.groupby("user_id")["art"].agg(set).to_dict()
    # Arten, die pro User über eine Gruppe "abgedeckt" sind (Gruppe einer erkannten Zeile)
    gruppe_je_user = {}
    for uid, g in zip(erk["user_id"], erk["gruppe"]):
        gruppe_je_user.setdefault(uid, set()).update(_gruppen_arten(g))

    # Treffer je echter Allergie
    t = wahr.copy()
    t["direkt"] = [a in erk_je_user.get(u, set()) for u, a in zip(t["user_id"], t["art"])]
    t["ueber_gruppe"] = [(not d) and a in gruppe_je_user.get(u, set())
                         for u, a, d in zip(t["user_id"], t["art"], t["direkt"])]

    # Fehlalarme je erkannter Art
    f = erk[["user_id", "art", "gruppe"]].copy()
    f["echt"] = [(u, a) in wahr_set for u, a in zip(f["user_id"], f["art"])]

    def entschuldigt(u, a, g):
        echte = wahr_je_user.get(u, set())
        if _gruppen_arten(g) & echte:                       # gleiche Gruppe wie echte Allergie
            return True
        return any(a in kreuz.get(x, []) for x in echte)    # Kreuzreaktion einer echten Allergie

    f["entschuldigt"] = [(not echt) and entschuldigt(u, a, g)
                         for u, a, g, echt in zip(f["user_id"], f["art"], f["gruppe"], f["echt"])]

    nicht_allergiker = [u for u in user if not wahr_je_user.get(u)]
    ganz = [erk_je_user.get(u, set()) == wahr_je_user.get(u, set()) for u in user]

    # je Art
    zeilen = []
    for art in POLLEN:
        ta, fa = t[t["art"] == art], f[f["art"] == art]
        zeilen.append({
            "art": art,
            "n_allergisch": len(ta),
            "treffer": _anteil(ta["direkt"].sum(), len(ta)),
            "treffer_mit_gruppe": _anteil((ta["direkt"] | ta["ueber_gruppe"]).sum(), len(ta)),
            "n_erkannt": len(fa),
            "fehlalarm_anteil": _anteil((~fa["echt"]).sum(), len(fa)),
            "fehlalarm_nachsichtig": _anteil((~fa["echt"] & ~fa["entschuldigt"]).sum(), len(fa)),
        })
    pro_art = pd.DataFrame(zeilen).set_index("art")

    nach_staerke = None
    if "empfindlichkeit" in t and t["empfindlichkeit"].nunique() >= 3:
        t["staerke"] = pd.qcut(t["empfindlichkeit"], 3, labels=["schwach", "mittel", "stark"], duplicates="drop")
        nach_staerke = t.groupby("staerke", observed=True)["direkt"].agg(treffer="mean", n="size")

    return {
        "treffer": _anteil(t["direkt"].sum(), len(t)),
        "treffer_mit_gruppe": _anteil((t["direkt"] | t["ueber_gruppe"]).sum(), len(t)),
        "gruppentreffer": _anteil(t["ueber_gruppe"].sum(), len(t)),
        "fehlalarm_anteil": _anteil((~f["echt"]).sum(), len(f)),
        "fehlalarm_nachsichtig": _anteil((~f["echt"] & ~f["entschuldigt"]).sum(), len(f)),
        "nicht_allergiker_alarm": _anteil(sum(bool(erk_je_user.get(u)) for u in nicht_allergiker), len(nicht_allergiker)),
        "ganz_richtig": _anteil(sum(ganz), len(user)),
        "n_user": len(user),
        "n_allergien": len(t),
        "n_erkannt": len(f),
        "pro_art": pro_art,
        "nach_staerke": nach_staerke,
    }


def kennzahlen_zeile(name: str, k: dict) -> dict:
    """Eine Tabellenzeile aus dem Ergebnis von `bewerte` (ohne die DataFrames)."""
    return {"experiment": name, **{x: v for x, v in k.items() if not isinstance(v, pd.DataFrame) and v is not None}}


# ── Messlatte ───────────────────────────────────────────────────────────────
def korrelationen(symptome: pd.DataFrame, pollen: pd.DataFrame) -> pd.DataFrame:
    """Pearson-Korrelation Symptom gegen log(1 + Pollen) je User und Art.

    Nur Eintragstage mit Messung der Art. Keine Streuung -> Korrelation 0.
    Rückgabe im Format von `ergebnis` (effekt = Korrelation, erkannt noch False).
    """
    m = symptome[["user_id", "station", "date", "symptom"]].merge(
        pollen[["station", "date", "art", "wert"]], on=["station", "date"], how="inner")
    m["x"] = np.log1p(m["wert"].clip(lower=0))
    m["y"] = m["symptom"].astype(float)
    m["xx"], m["yy"], m["xy"] = m["x"] ** 2, m["y"] ** 2, m["x"] * m["y"]
    s = m.groupby(["user_id", "art"])[["x", "y", "xx", "yy", "xy"]].sum()
    n = m.groupby(["user_id", "art"]).size()
    cov = s["xy"] - s["x"] * s["y"] / n
    vx = s["xx"] - s["x"] ** 2 / n
    vy = s["yy"] - s["y"] ** 2 / n
    with np.errstate(invalid="ignore", divide="ignore"):
        r = cov / np.sqrt(vx * vy)
    r = r.where((vx > 1e-12) & (vy > 1e-12) & (n >= 3), 0.0).fillna(0.0)

    # vollständiges Raster: 7 Zeilen pro User, auch wenn eine Art keine Messung hat
    raster = pd.MultiIndex.from_product([sorted(symptome["user_id"].unique()), POLLEN], names=["user_id", "art"])
    out = r.reindex(raster, fill_value=0.0).rename("effekt").reset_index()
    out["p_wert"] = np.nan
    out["p_korr"] = np.nan
    out["erkannt"] = False
    out["gruppe"] = ""
    return out


def kalibriere_grenze(effekte: pd.DataFrame, wahrheit: pd.DataFrame, ziel: float = 0.05) -> float:
    """Grenze so, dass etwa `ziel` der Nicht-Allergiker mindestens eine Erkennung haben.

    = (1 - ziel)-Quantil der grössten Korrelation je Nicht-Allergiker.
    Auf einem EIGENEN Kalibrier-Datensatz (anderer seed) aufrufen, nicht auf dem Testdatensatz.
    """
    allergiker = set(wahrheit.loc[wahrheit["art"] != "keine", "user_id"])
    na = effekte[~effekte["user_id"].isin(allergiker)]
    if na.empty:
        raise ValueError("Keine Nicht-Allergiker zum Kalibrieren.")
    return float(na.groupby("user_id")["effekt"].max().quantile(1 - ziel))


def messlatte(symptome: pd.DataFrame, pollen: pd.DataFrame, grenze: float) -> pd.DataFrame:
    """Vergleichsmethode: erkannt, wenn Korrelation > grenze. Format wie `ergebnis`."""
    out = korrelationen(symptome, pollen)
    out["erkannt"] = out["effekt"] > grenze
    return out


# ── Experiment-Hilfen ───────────────────────────────────────────────────────
def erste_tage(symptome: pd.DataFrame, n: int | None) -> pd.DataFrame:
    """Nur die ersten `n` Eintragstage pro User (None = alle)."""
    if n is None:
        return symptome
    s = symptome.sort_values(["user_id", "date"])
    return s[s.groupby("user_id").cumcount() < n].reset_index(drop=True)
