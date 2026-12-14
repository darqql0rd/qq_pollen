"""NUR PLATZHALTER zum Testen der Auswertung (Denis) – nicht für den Bericht.

Ersetzt vorübergehend Florians `src/symptome_sim.py` und Melvins
`src/symptome_schaetzer.py`, solange diese noch nicht auf master sind.
Gleiche Schnittstellen wie in docs/arbeitsdokumente/ANLEITUNG_AUSWERTUNG_DENIS.md:

    simuliere(pollen, n_user, einstellungen=None, seed=0) -> (symptome, wahrheit)
    schaetze(symptome_user, pollen) -> ergebnis   # 7 Zeilen für EINEN User

Notebook 09 nimmt automatisch die echten Module, sobald es sie gibt.
Zahlen aus diesem Platzhalter sagen NICHTS über Melvins Methode aus.
"""
import numpy as np
import pandas as pd
from scipy import stats

from src.config import POLLEN, THRESHOLDS

STANDARD = {
    "saisons": 1,              # Anzahl Saisons (1. Jan – 31. Jul) pro User
    "anteil_fehltage": 0.3,    # Anteil Tage ohne Eintrag
    "rauschen_pollen": 0.3,    # Pollen beim User = Station * exp(N(0, x))
    "rauschen_symptome": 0.5,  # Standardabweichung auf dem Symptom-Niveau
    "kreuzreaktion": True,     # Birkenallergiker reagieren schwächer auch auf Hasel/Erle
    "unpassend": False,        # Annahmen verletzt: Verzögerung 2 Tage, Gewöhnung, Tagesform
}
ANTEIL_ARTEN = {"hasel": .12, "erle": .10, "esche": .12, "birke": .22, "buche": .05, "eiche": .05, "graeser": .34}
KREUZ_FAKTOR = 0.5


def simuliere(pollen: pd.DataFrame, n_user: int, einstellungen: dict | None = None, seed: int = 0):
    e = {**STANDARD, **(einstellungen or {})}
    rng = np.random.default_rng(seed)
    breit = pollen.pivot_table(index=["station", "date"], columns="art", values="wert").reindex(columns=POLLEN)
    stationen = sorted(pollen["station"].unique())
    jahre = sorted(pollen["date"].dt.year.unique())

    symptome, wahrheit = [], []
    for uid in range(n_user):
        st = rng.choice(stationen)
        start = rng.integers(0, len(jahre) - e["saisons"] + 1)
        tage = pd.DatetimeIndex([])
        for j in jahre[start:start + e["saisons"]]:
            tage = tage.append(pd.date_range(f"{j}-01-01", f"{j}-07-31"))
        p = breit.loc[st].reindex(tage)
        p = p.interpolate(limit=3).fillna(0.0)                     # Lücken der Station
        p = p * np.exp(rng.normal(0, e["rauschen_pollen"], p.shape))

        anzahl = rng.choice([0, 1, 2], p=[.4, .45, .15])
        arten = list(rng.choice(POLLEN, size=anzahl, replace=False, p=[ANTEIL_ARTEN[a] for a in POLLEN]))
        if not arten:
            wahrheit.append({"user_id": uid, "art": "keine", "empfindlichkeit": 0.0, "schwelle": np.nan})

        niveau = np.zeros(len(tage))
        if e["unpassend"]:
            p = p.shift(2).fillna(0.0)                              # Symptome 2 Tage verzögert
        for a in arten:
            empf = rng.uniform(0.4, 1.4)
            schw = THRESHOLDS[a][1] * rng.uniform(0.5, 2)
            wahrheit.append({"user_id": uid, "art": a, "empfindlichkeit": empf, "schwelle": schw})
            reiz = empf * np.maximum(0, np.log1p(p[a].to_numpy()) - np.log1p(schw))
            if e["unpassend"]:
                reiz = reiz * np.exp(-np.arange(len(tage)) / 90)    # Gewöhnung / Medikamente
            niveau += reiz
            if e["kreuzreaktion"] and a == "birke":
                for k in ("hasel", "erle"):
                    niveau += KREUZ_FAKTOR * empf * np.maximum(0, np.log1p(p[k].to_numpy()) - np.log1p(schw))
        if e["unpassend"]:
            niveau += rng.normal(0, 0.6) + 0.5 * np.sin(np.arange(len(tage)) / 9 + rng.uniform(0, 6))
        niveau += rng.normal(0, e["rauschen_symptome"], len(tage))
        symp = np.clip(np.rint(niveau), 0, 3).astype(int)
        da = rng.random(len(tage)) >= e["anteil_fehltage"]
        symptome.append(pd.DataFrame({"user_id": uid, "station": st, "date": tage[da], "symptom": symp[da]}))

    return pd.concat(symptome, ignore_index=True), pd.DataFrame(wahrheit)


def _holm(p: np.ndarray) -> np.ndarray:
    o = np.argsort(p)
    k = len(p)
    adj = np.maximum.accumulate((k - np.arange(k)) * p[o])
    out = np.empty(k)
    out[o] = np.minimum(adj, 1)
    return out


def schaetze(symptome_user: pd.DataFrame, pollen: pd.DataFrame) -> pd.DataFrame:
    """Einfache lineare Regression Symptom ~ log(1+Pollen) aller Arten, einseitiger t-Test, Holm."""
    uid = symptome_user["user_id"].iloc[0]
    st = symptome_user["station"].iloc[0]
    x = (pollen[pollen["station"] == st].pivot_table(index="date", columns="art", values="wert")
         .reindex(columns=POLLEN))
    d = symptome_user.set_index("date")[["symptom"]].join(np.log1p(x), how="inner").fillna(0.0)
    aktiv = [a for a in POLLEN if d[a].std() > 1e-9]
    effekt = dict.fromkeys(POLLEN, 0.0)
    pw = dict.fromkeys(POLLEN, 1.0)
    if len(d) > len(aktiv) + 2 and aktiv:
        X = np.column_stack([np.ones(len(d)), d[aktiv].to_numpy()])
        y = d["symptom"].to_numpy(float)
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        rest = y - X @ beta
        dof = len(y) - X.shape[1]
        s2 = rest @ rest / dof
        se = np.sqrt(np.diag(s2 * np.linalg.pinv(X.T @ X)))[1:]
        t = np.divide(beta[1:], se, out=np.zeros_like(se), where=se > 0)
        for a, b, ti in zip(aktiv, beta[1:], t):
            effekt[a], pw[a] = float(b), float(stats.t.sf(ti, dof))
    p = np.array([pw[a] for a in POLLEN])
    pk = _holm(p)
    korr = d[aktiv].corr() if len(aktiv) > 1 else pd.DataFrame()
    gruppen = {}
    for a in aktiv:
        partner = [b for b in aktiv if b != a and korr.loc[a, b] > 0.8]
        gruppen[a] = "/".join(sorted([a, *partner], key=POLLEN.index)) if partner else ""
    return pd.DataFrame({
        "user_id": uid, "art": POLLEN,
        "effekt": [effekt[a] for a in POLLEN], "p_wert": p, "p_korr": pk,
        "erkannt": [(pk[i] < 0.05) and effekt[a] > 0 for i, a in enumerate(POLLEN)],
        "gruppe": [gruppen.get(a, "") for a in POLLEN],
    })
