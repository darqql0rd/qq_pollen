"""Schätzer: Zu welchen Pollenarten passen die Symptome eines Users?

Schnittstelle (siehe ANLEITUNG_SCHAETZER_MELVIN.md):
    schaetze(symptome_user, pollen) -> ergebnis für EINEN User

    symptome_user: user_id, station, date, symptom   (Ganzzahl 0-3, Tag ohne Eintrag = keine Zeile)
    pollen:        station, date, art, wert          (Tagesmittel Pollen/m³)
    ergebnis:      user_id, art, effekt, p_wert, p_korr, erkannt, gruppe   (7 Zeilen, eine pro Art)

Vorgehen
1. Merkmal pro Art: log(1 + Pollen), Mittel aus heute und gestern (Symptome hinken nach).
2. Regression Symptom ~ 7 Merkmale + Konstante, alle Arten gleichzeitig, Koeffizienten >= 0 (NNLS).
   Merkmale standardisiert -> `effekt` = Symptomanstieg pro Standardabweichung des Merkmals.
3. p-Wert per Permutationstest: Symptomreihe innerhalb jeder Saison zirkulär verschieben
   (erhält die Abhängigkeit zwischen den Tagen), Regression für alle Verschiebungen neu rechnen.
   Hinweis: Bei einer Saison ist der kleinste mögliche p-Wert 1/(Anzahl Tage). Nach der
   Holm-Korrektur (x7) braucht es darum mindestens ca. 140 Tage, damit etwas erkannt werden kann.
4. Holm-Korrektur für die 7 Tests -> `p_korr`; erkannt = p_korr < 0.05 und effekt > 0.
5. Arten mit sehr ähnlichen Pollenreihen (Korrelation > 0.8) bekommen dieselbe `gruppe`.
"""
import numpy as np
import pandas as pd
from scipy.optimize import nnls

from .config import POLLEN

SPALTEN = ["user_id", "art", "effekt", "p_wert", "p_korr", "erkannt", "gruppe"]

N_PERM = 999          # höchstens so viele Verschiebungen im Permutationstest
ALPHA = 0.05
KORR_GRUPPE = 0.8     # ab dieser Korrelation gelten zwei Arten als nicht trennbar
MIN_TAGE = 20         # weniger Tage: keine Schätzung möglich


def schaetze(symptome_user: pd.DataFrame, pollen: pd.DataFrame, *,
             n_perm: int = N_PERM, seed: int = 0) -> pd.DataFrame:
    """Ergebnis für EINEN User: 7 Zeilen, eine pro Pollenart (Reihenfolge wie POLLEN)."""
    user_id = symptome_user["user_id"].iloc[0]
    B, gruppe = _effekte(symptome_user, pollen, n_perm, seed)
    if B is None:                             # zu wenige Tage
        return _ergebnis(user_id, np.full(7, np.nan), np.ones(7), np.ones(7), gruppe)

    effekt = B[:, 0]
    p_wert = np.ones(7)
    anzahl = B.shape[1] - 1                   # tatsächliche Anzahl Verschiebungen
    if anzahl > 0:
        p_wert = (1 + (B[:, 1:] >= B[:, [0]]).sum(axis=1)) / (1 + anzahl)
    p_wert[effekt <= 0] = 1.0                 # kein Effekt -> nichts zu erkennen
    p_korr = holm(p_wert)
    return _ergebnis(user_id, effekt, p_wert, p_korr, gruppe)


def permutationen(symptome_user: pd.DataFrame, pollen: pd.DataFrame, *,
                  n_perm: int = N_PERM, seed: int = 0) -> pd.DataFrame:
    """Für Grafiken: Effekt pro Art, Spalte 0 = echte Reihe, weitere Spalten = Verschiebungen."""
    B, _ = _effekte(symptome_user, pollen, n_perm, seed)
    if B is None:
        return pd.DataFrame(index=pd.Index(POLLEN, name="art"))
    return pd.DataFrame(B, index=pd.Index(POLLEN, name="art"))


def _effekte(symptome_user, pollen, n_perm, seed):
    """Effektmatrix (7 x (1 + Verschiebungen)) und Gruppen; B = None bei zu wenigen Tagen."""
    station = symptome_user["station"].mode().iloc[0]
    X, y, saison = _daten_zusammenfuehren(symptome_user, pollen, station)
    gruppe = _gruppen(X)
    if len(y) < MIN_TAGE:
        return None, gruppe

    # Standardisieren; zentrieren ersetzt die Konstante (exakt, auch mit NNLS)
    sd = X.std(axis=0)
    nutzbar = sd > 0
    Xs = (X[:, nutzbar] - X[:, nutzbar].mean(axis=0)) / sd[nutzbar]

    # Alle Zielspalten auf einmal: echte Reihe + verschobene Reihen
    rng = np.random.default_rng(seed)
    Y = np.column_stack([y, _verschiebungen(y, saison, n_perm, rng)])
    Y = Y - Y.mean(axis=0)

    B = np.zeros((7, Y.shape[1]))             # nicht nutzbare Arten (konstant): Effekt 0
    B[nutzbar] = _nnls_viele(Xs, Y)
    return B, gruppe


# ---------------------------------------------------------------- Daten

def _daten_zusammenfuehren(symptome_user, pollen, station):
    """Merkmalsmatrix X (Tage x 7), Symptome y und Saison (Jahr) pro Tag."""
    p = pollen[pollen["station"] == station].copy()
    p["date"] = pd.to_datetime(p["date"]).dt.normalize()
    breit = p.pivot_table(index="date", columns="art", values="wert", aggfunc="mean")
    breit = breit.reindex(columns=POLLEN)

    # Lückenloser Kalender, damit "gestern" wirklich der Vortag ist
    if len(breit):
        breit = breit.reindex(pd.date_range(breit.index.min(), breit.index.max(), freq="D"))
    f = np.log1p(breit.clip(lower=0))
    merkmal = pd.concat([f, f.shift(1)]).groupby(level=0).mean()   # Mittel heute/gestern, NaN ignoriert

    s = symptome_user.copy()
    s["date"] = pd.to_datetime(s["date"]).dt.normalize()
    s = s.groupby("date", as_index=True)["symptom"].mean().sort_index()

    d = merkmal.reindex(s.index)
    d["symptom"] = s
    d = d.dropna(subset=["symptom"])
    # Arten, die an der Station gar nicht gemessen werden: Merkmal 0 (wird dann nicht geschätzt)
    ganz_leer = d[POLLEN].isna().all()
    d.loc[:, ganz_leer[ganz_leer].index] = 0.0
    d = d.dropna()                            # Tage ohne Pollenmessung (heute und gestern) weglassen

    return d[POLLEN].to_numpy(float), d["symptom"].to_numpy(float), d.index.year.to_numpy()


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


# ---------------------------------------------------------------- Permutationstest

def _verschiebungen(y, saison, n_perm, rng):
    """Kopien von y, jede Saison für sich zirkulär verschoben (eine Spalte pro Verschiebung).

    Es werden ALLE Verschiebungen 1..n-1 verwendet, auch die kleinen. Nur grosse Verschiebungen
    (z. B. 30-180 Tage) zu nehmen, macht den Test zu optimistisch: Die echte Reihe wird dann nicht
    mehr mit ihren ähnlichen Nachbarn verglichen. In einer Kontrolle mit Nicht-Allergikern war
    der Anteil p < 0.05 damit doppelt so hoch wie mit allen Verschiebungen.

    Eine Saison mit höchstens n_perm + 1 Tagen: jede Verschiebung genau einmal (exakter Test).
    Sonst (mehrere Saisons oder sehr lange Saison): n_perm zufällige Verschiebungen,
    jede Saison unabhängig.
    """
    saisons = np.unique(saison)
    if len(saisons) == 1 and len(y) - 1 <= n_perm:
        n = len(y)
        k = np.arange(1, n)
        return y[(np.arange(n)[:, None] - k[None, :]) % n]

    Y = np.empty((len(y), n_perm))
    for s in saisons:
        idx = np.flatnonzero(saison == s)
        n = len(idx)
        if n < 2:
            Y[idx, :] = y[idx, None]
            continue
        k = rng.integers(1, n, size=n_perm)
        pos = (np.arange(n)[:, None] - k[None, :]) % n
        Y[idx, :] = y[idx][pos]
    return Y


def _nnls_viele(X, Y):
    """NNLS für viele Zielspalten. QR einmal, danach nur noch 7x7-Probleme."""
    if X.shape[1] == 0:
        return np.zeros((0, Y.shape[1]))
    Q, R = np.linalg.qr(X)                    # ||y - Xb|| = ||Q'y - Rb|| + konst.
    Z = Q.T @ Y                               # alle Verschiebungen auf einmal als Matrix
    B = np.empty((X.shape[1], Y.shape[1]))
    for j in range(Y.shape[1]):
        B[:, j] = nnls(R, Z[:, j])[0]
    return B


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
