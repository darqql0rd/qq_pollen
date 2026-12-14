"""Schätzer: Zu welchen Pollenarten passen die Symptome eines Users?

Schnittstelle (siehe docs/arbeitsdokumente/ANLEITUNG_SCHAETZER_MELVIN.md):
    schaetze(symptome_user, pollen) -> ergebnis für EINEN User

    symptome_user: user_id, station, date, symptom   (Ganzzahl 0-3, Tag ohne Eintrag = keine Zeile)
    pollen:        station, date, art, wert          (Tagesmittel Pollen/m³)
    ergebnis:      user_id, art, effekt, p_wert, p_korr, erkannt, gruppe   (7 Zeilen, eine pro Art)

Vorgehen
1. Merkmal pro Art: log(1 + Pollen), Mittel aus heute und gestern (Symptome hinken nach).
2. Regression Symptom ~ 7 Merkmale + Konstante, alle Arten gleichzeitig, Koeffizienten >= 0 (NNLS).
   Merkmale standardisiert -> `effekt` = Symptomanstieg pro Standardabweichung des Merkmals.
3. p-Wert aus einer Nullverteilung: Wie gross wird der Effekt, wenn die Symptome des Users
   gegen Pollen gerechnet werden, mit denen sie nichts zu tun haben können?
   methode="tausch" (Standard): Pollenreihen ANDERER Jahre und Stationen, jeweils zusätzlich
       zufällig zirkulär verschoben. Die Symptomreihe bleibt unverändert, also auch ihre
       Abhängigkeit von Tag zu Tag. Gibt viele Vergleiche (Standard 1999).
   methode="verschiebung": nur die eigene Pollenreihe, Symptome zirkulär verschoben. Hat bei einer
       Saison nur so viele Vergleiche wie Tage: kleinster p-Wert 1/(Anzahl Tage), nach Holm (x7)
       braucht es ca. 140 Tage, damit überhaupt etwas erkannt werden kann.
   Vergleich mit Denis' Platzhalter-Simulator, 1 Saison: "tausch" erkennt 49 % statt 34 % der
   Allergien, Nicht-Allergiker mit Fehlalarm in beiden Fällen ca. 5 %.
4. Holm-Korrektur für die 7 Tests -> `p_korr`; erkannt = p_korr < 0.05 und effekt > 0.
5. Arten mit sehr ähnlichen Pollenreihen (Korrelation > 0.8) bekommen dieselbe `gruppe`.
"""
import weakref
import zlib

import numpy as np
import pandas as pd
from scipy.optimize import nnls

from .config import POLLEN

SPALTEN = ["user_id", "art", "effekt", "p_wert", "p_korr", "erkannt", "gruppe"]

N_NULL = 1999         # Anzahl Vergleiche in der Nullverteilung
ALPHA = 0.05
KORR_GRUPPE = 0.8     # ab dieser Korrelation gelten zwei Arten als nicht trennbar
MIN_TAGE = 20         # weniger Tage: keine Schätzung möglich
MIN_ABDECKUNG = 0.8   # Pollenreihe (Station, Jahr) nur als Vergleich, wenn so viele Tage gemessen
SAISON_TAGE = 213     # 1. Januar bis 31. Juli (Schaltjahr)


def schaetze(symptome_user: pd.DataFrame, pollen: pd.DataFrame, *, methode: str = "tausch",
             n_null: int = N_NULL, seed: int = 0) -> pd.DataFrame:
    """Ergebnis für EINEN User: 7 Zeilen, eine pro Pollenart (Reihenfolge wie POLLEN)."""
    user_id = symptome_user["user_id"].iloc[0]
    B, gruppe = _effekte(symptome_user, pollen, methode, n_null, seed)
    if B is None:                             # zu wenige Tage
        return _ergebnis(user_id, np.full(7, np.nan), np.ones(7), np.ones(7), gruppe)

    effekt = B[:, 0]
    p_wert = np.ones(7)
    anzahl = B.shape[1] - 1
    if anzahl > 0:
        p_wert = (1 + (B[:, 1:] >= B[:, [0]]).sum(axis=1)) / (1 + anzahl)
    p_wert[effekt <= 0] = 1.0                 # kein Effekt -> nichts zu erkennen
    p_korr = holm(p_wert)
    return _ergebnis(user_id, effekt, p_wert, p_korr, gruppe)


def nullverteilung(symptome_user: pd.DataFrame, pollen: pd.DataFrame, *, methode: str = "tausch",
                   n_null: int = N_NULL, seed: int = 0) -> pd.DataFrame:
    """Für Grafiken: Effekt pro Art, Spalte 0 = echte Daten, weitere Spalten = Nullverteilung."""
    B, _ = _effekte(symptome_user, pollen, methode, n_null, seed)
    if B is None:
        return pd.DataFrame(index=pd.Index(POLLEN, name="art"))
    return pd.DataFrame(B, index=pd.Index(POLLEN, name="art"))


def _effekte(symptome_user, pollen, methode, n_null, seed):
    """Effektmatrix 7 x (1 + n_null): Spalte 0 echt, Rest Nullverteilung. None bei zu wenigen Tagen."""
    user_id = symptome_user["user_id"].iloc[0]
    station = symptome_user["station"].mode().iloc[0]
    X, y, tage = _daten_zusammenfuehren(symptome_user, pollen, station)
    gruppe = _gruppen(X)
    if len(y) < MIN_TAGE:
        return None, gruppe

    # Zufall je User verschieden, aber reproduzierbar
    rng = np.random.default_rng([seed, zlib.crc32(str(user_id).encode())])
    yc = y - y.mean()                          # zentrieren ersetzt die Konstante (exakt, auch mit NNLS)
    echt = _nnls_batch(X[None], yc)[0]

    if methode == "tausch":
        Xn = _tausch(tage, pollen, station, n_null, rng)
        if Xn is not None:
            return np.column_stack([echt, _nnls_batch(Xn, yc).T]), gruppe
        methode = "verschiebung"               # keine anderen Pollenreihen vorhanden
    if methode != "verschiebung":
        raise ValueError(f"Unbekannte methode {methode!r}: 'tausch' oder 'verschiebung'")

    Y = _verschiebungen(y, tage.year.to_numpy(), n_null, rng)
    Y = Y - Y.mean(axis=0)
    sd = X.std(axis=0)
    ok = sd > 0
    B = np.zeros((7, Y.shape[1]))
    if ok.any():
        B[ok] = _nnls_viele((X[:, ok] - X[:, ok].mean(axis=0)) / sd[ok], Y)
    return np.column_stack([echt, B]), gruppe


# ---------------------------------------------------------------- Daten

def _merkmale(breit):
    """log(1 + Pollen), Mittel aus heute und gestern (fehlt einer der beiden Tage: der andere)."""
    f = np.log1p(breit.clip(lower=0))
    return pd.concat([f, f.shift(1)]).groupby(level=0).mean()


def _breit(pollen, station):
    p = pollen[pollen["station"] == station]
    breit = p.pivot_table(index=pd.to_datetime(p["date"]).dt.normalize(), columns="art",
                          values="wert", aggfunc="mean").reindex(columns=POLLEN)
    if len(breit):                             # lückenloser Kalender: "gestern" ist der Vortag
        breit = breit.reindex(pd.date_range(breit.index.min(), breit.index.max(), freq="D"))
    return breit


def _daten_zusammenfuehren(symptome_user, pollen, station):
    """Merkmalsmatrix X (Tage x 7), Symptome y und die zugehörigen Tage."""
    merkmal = _merkmale(_breit(pollen, station))
    s = symptome_user.assign(date=pd.to_datetime(symptome_user["date"]).dt.normalize())
    s = s.groupby("date")["symptom"].mean().sort_index()

    d = merkmal.reindex(s.index)
    d["symptom"] = s
    # Arten, die an der Station gar nicht gemessen werden: Merkmal 0 (wird dann nicht geschätzt)
    ganz_leer = d[POLLEN].isna().all()
    d.loc[:, ganz_leer[ganz_leer].index] = 0.0
    d = d.dropna()                            # Tage ohne Pollenmessung (heute und gestern) weglassen
    return d[POLLEN].to_numpy(float), d["symptom"].to_numpy(float), d.index


def _gruppen(X):
    """Union-Find über Artenpaare mit Korrelation > KORR_GRUPPE."""
    gruppe = [""] * 7
    if len(X) < 3:
        return gruppe
    with np.errstate(invalid="ignore", divide="ignore"):
        c = np.corrcoef(X, rowvar=False)
    eltern = list(range(7))

    def wurzel(i):
        while eltern[i] != i:
            eltern[i] = eltern[eltern[i]]
            i = eltern[i]
        return i

    for i in range(7):
        for j in range(i + 1, 7):
            if np.isfinite(c[i, j]) and c[i, j] > KORR_GRUPPE:
                eltern[wurzel(j)] = wurzel(i)
    mitglieder = {}
    for i in range(7):
        mitglieder.setdefault(wurzel(i), []).append(i)
    for idx in mitglieder.values():
        if len(idx) > 1:
            name = "/".join(POLLEN[i] for i in idx)
            for i in idx:
                gruppe[i] = name
    return gruppe


# ---------------------------------------------------------------- Nullverteilung "tausch"

_KALENDER = {}   # id(pollen) -> (weakref auf pollen, Quellen, Array)


def _kalender(pollen):
    """Alle vollständigen Pollenreihen (Station, Jahr) als Array (Quellen x SAISON_TAGE x 7).

    Tag 0 = 1. Januar. Lücken werden linear aufgefüllt; Reihen mit weniger als MIN_ABDECKUNG
    gemessenen Tagen werden nicht verwendet (aufgefüllte Lücken wären keine echten Pollenreihen).
    Wird pro pollen-Tabelle nur einmal berechnet (Denis ruft den Schätzer für viele User auf).
    """
    eintrag = _KALENDER.get(id(pollen))
    if eintrag is not None and eintrag[0]() is pollen:
        return eintrag[1], eintrag[2]
    quellen, arrays = [], []
    for st in sorted(pollen["station"].unique()):
        breit = _breit(pollen, st)
        for j in sorted(breit.index.year.unique()):
            kal = pd.date_range(f"{j}-01-01", periods=SAISON_TAGE, freq="D")
            b = breit.reindex(pd.date_range(kal[0] - pd.Timedelta(days=1), kal[-1]))
            if b.iloc[1:].notna().all(axis=1).mean() < MIN_ABDECKUNG:
                continue
            b = b.interpolate(limit_direction="both").fillna(0.0)
            arrays.append(_merkmale(b).iloc[1:].to_numpy(float))
            quellen.append((st, j))
    arr = np.stack(arrays) if arrays else np.zeros((0, SAISON_TAGE, 7))
    try:
        _KALENDER[id(pollen)] = (weakref.ref(pollen), quellen, arr)
    except TypeError:
        pass
    return quellen, arr


def _tausch(tage, pollen, station, n_null, rng):
    """n_null Merkmalsmatrizen (n_null x Tage x 7) aus Pollen anderer Stationen/Jahre.

    Pro Vergleich und Saison: zufällige andere Quelle (nicht die eigene Station im selben Jahr)
    und zufällige zirkuläre Verschiebung um 0..SAISON_TAGE-1 Tage.
    """
    quellen, arr = _kalender(pollen)
    tag = (tage - pd.to_datetime(tage.year.astype(str) + "-01-01")).days.to_numpy()
    jahr = tage.year.to_numpy()
    Xn = np.empty((n_null, len(tage), 7))
    for j in np.unique(jahr):
        idx = np.flatnonzero(jahr == j)
        erlaubt = np.array([i for i, q in enumerate(quellen) if q != (station, j)])
        if len(erlaubt) == 0:
            return None
        q = erlaubt[rng.integers(0, len(erlaubt), size=n_null)]
        k = rng.integers(0, SAISON_TAGE, size=n_null)
        pos = (np.minimum(tag[idx], SAISON_TAGE - 1)[None, :] + k[:, None]) % SAISON_TAGE
        Xn[:, idx, :] = arr[q[:, None], pos]
    return Xn


def _nnls_batch(Xn, yc):
    """NNLS für viele Merkmalsmatrizen (D x Tage x 7) und dieselben Symptome -> D x 7.

    Merkmale pro Matrix standardisiert. QR für alle Matrizen auf einmal, danach nur 7x7-Probleme.
    """
    mu = Xn.mean(axis=1, keepdims=True)
    sd = Xn.std(axis=1, keepdims=True)
    ok = sd > 0
    Xs = np.where(ok, (Xn - mu) / np.where(ok, sd, 1.0), 0.0)
    Q, R = np.linalg.qr(Xs)                   # ||y - Xb|| = ||Q'y - Rb|| + konst.
    Z = np.einsum("dnk,n->dk", Q, yc)
    B = np.empty((len(Xn), 7))
    for d in range(len(Xn)):
        B[d] = nnls(R[d], Z[d])[0]
    B[~ok[:, 0, :]] = 0.0                     # konstante Merkmale: kein Effekt
    return B


# ---------------------------------------------------------------- Nullverteilung "verschiebung"

def _verschiebungen(y, saison, n_null, rng):
    """Kopien von y, jede Saison für sich zirkulär verschoben (eine Spalte pro Verschiebung).

    Es werden ALLE Verschiebungen 1..n-1 verwendet, auch die kleinen. Nur grosse Verschiebungen
    (z. B. 30-180 Tage) zu nehmen, macht den Test zu optimistisch: Die echte Reihe wird dann nicht
    mehr mit ihren ähnlichen Nachbarn verglichen. In einer Kontrolle mit Nicht-Allergikern war
    der Anteil p < 0.05 damit doppelt so hoch wie mit allen Verschiebungen.
    """
    saisons = np.unique(saison)
    if len(saisons) == 1 and len(y) - 1 <= n_null:   # eine Saison: jede Verschiebung genau einmal
        n = len(y)
        k = np.arange(1, n)
        return y[(np.arange(n)[:, None] - k[None, :]) % n]

    Y = np.empty((len(y), n_null))
    for s in saisons:
        idx = np.flatnonzero(saison == s)
        n = len(idx)
        if n < 2:
            Y[idx, :] = y[idx, None]
            continue
        k = rng.integers(1, n, size=n_null)
        Y[idx, :] = y[idx][(np.arange(n)[:, None] - k[None, :]) % n]
    return Y


def _nnls_viele(X, Y):
    """NNLS für eine Merkmalsmatrix und viele Zielspalten."""
    Q, R = np.linalg.qr(X)
    Z = Q.T @ Y
    B = np.empty((X.shape[1], Y.shape[1]))
    for j in range(Y.shape[1]):
        B[:, j] = nnls(R, Z[:, j])[0]
    return B


# ---------------------------------------------------------------- Korrektur und Ausgabe

def holm(p):
    """Holm-Korrektur, Werte in Originalreihenfolge, höchstens 1."""
    p = np.asarray(p, float)
    m = len(p)
    ordnung = np.argsort(p)
    korr = np.maximum.accumulate(p[ordnung] * (m - np.arange(m)))
    out = np.empty(m)
    out[ordnung] = np.minimum(korr, 1.0)
    return out


def _ergebnis(user_id, effekt, p_wert, p_korr, gruppe):
    erkannt = (p_korr < ALPHA) & (np.nan_to_num(effekt) > 0)
    return pd.DataFrame({
        "user_id": user_id, "art": POLLEN, "effekt": effekt, "p_wert": p_wert,
        "p_korr": p_korr, "erkannt": erkannt.astype(bool), "gruppe": gruppe,
    })[SPALTEN]
