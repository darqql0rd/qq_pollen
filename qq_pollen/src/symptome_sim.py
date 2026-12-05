"""Simulator für die Allergie-Einschätzung aus Symptomen (Teil A, Florian).

    from src.symptome_daten import lade_pollen
    from src.symptome_sim import simuliere, STANDARD, pruefe
    pollen = lade_pollen()
    symptome, wahrheit = simuliere(pollen, n_user=100, seed=1)
    pruefe(symptome, wahrheit)

Erfindet User mit einer festgelegten Allergie und berechnet, welche Symptome
(0-3) sie an jedem Tag der Saison (1. Januar bis 31. Juli) eintragen würden.

GERÜST (Stand 05.12.2026): Jeder Schritt hat schon eine ganz einfache erste
Version, damit das Ganze von Anfang an läuft. Die Stellen mit "TODO Schritt N"
baust du der Reihe nach aus (Reihenfolge siehe ANLEITUNG_SIM_FLORIAN.md).

Schnittstelle (nicht ändern, Notebook 09 von Denis verlässt sich darauf):
    simuliere(pollen, n_user, einstellungen=None, seed=0) -> (symptome, wahrheit)
    symptome: user_id, station, date, symptom   (Ganzzahl 0-3, Tag ohne Eintrag = keine Zeile)
    wahrheit: user_id, art, empfindlichkeit, schwelle   (Nicht-Allergiker: art = "keine")
    STANDARD: Dictionary mit mindestens den Schlüsseln, die Notebook 09 verwendet:
              saisons, anteil_fehltage, rauschen_pollen, rauschen_symptome, kreuzreaktion, unpassend
"""
import numpy as np
import pandas as pd

from src.config import POLLEN, THRESHOLDS

# Alle Zahlen des Simulators an EINEM Ort. Die ersten sechs Schlüssel braucht Notebook 09,
# die übrigen sind deine eigenen. Im Bericht (Abschnitt Simulation) jeden Wert begründen.
STANDARD = {
    # --- von Notebook 09 verwendet (Namen nicht ändern) ---
    "saisons": 1,               # Anzahl Saisons pro User (aufeinanderfolgende Jahre)
    "anteil_fehltage": 0.3,     # Anteil Tage ohne Eintrag
    "rauschen_pollen": 0.3,     # Pollen beim User = Pollen der Station * exp(N(0, x))
    "rauschen_symptome": 0.5,   # Standardabweichung des täglichen Rauschens auf dem Symptom-Niveau
    "kreuzreaktion": True,      # Birkenallergiker reagieren abgeschwächt auch auf Hasel und Erle
    "unpassend": False,         # Annahmen absichtlich verletzt (Belastungstest)
    # --- eigene Werte ---
    "anteil_ohne_allergie": 0.2,
    "anteil_zwei_allergien": 0.4,   # unter den Allergikern
    "empfindlichkeit_von": 0.4,
    "empfindlichkeit_bis": 1.4,
    "saison_von": "01-01",
    "saison_bis": "07-31",
    "anteil_gestern": 0.3,  # wirksame Menge = 70 % heute + 30 % gestern
    "kreuz_faktor": 0.5,  # Reiz durch Hasel/Erle bei Birkenallergikern, relativ zur Birke
}

# Annahme (Reihenfolge laut MeteoSchweiz: Gräser, Birke, Esche, Hasel, Erle häufig; Buche, Eiche selten)
HAEUFIGKEIT = {"graeser": 0.35, "birke": 0.25, "esche": 0.12, "hasel": 0.10,
               "erle": 0.10, "buche": 0.04, "eiche": 0.04}

# ---------------------------------------------------------------------------
# Schritt 2: Profil eines Users
# ---------------------------------------------------------------------------
def _profil(rng, e) -> list[dict]:
    """Allergien eines Users: Liste von {"art", "empfindlichkeit", "schwelle"}; leer = keine Allergie."""
    if rng.random() < e["anteil_ohne_allergie"]:
        return []
    anzahl = 2 if rng.random() < e["anteil_zwei_allergien"] else 1
    w = np.array([HAEUFIGKEIT[a] for a in POLLEN])
    arten = rng.choice(POLLEN, size=anzahl, replace=False, p=w / w.sum())
    profil = []
    for a in arten:
        unten, oben = THRESHOLDS[a][1], THRESHOLDS[a][2]  # Grenze "mässig" bis "stark"
        schwelle = float(np.exp(rng.uniform(np.log(unten), np.log(oben))))
        empfindlichkeit = float(rng.uniform(e["empfindlichkeit_von"], e["empfindlichkeit_bis"]))
        profil.append({"art": str(a), "empfindlichkeit": empfindlichkeit, "schwelle": schwelle})
    return profil


# ---------------------------------------------------------------------------
# Schritt 3: Pollen beim User
# ---------------------------------------------------------------------------
def _pollen_des_users(breit, station, tage, rng, e) -> pd.DataFrame:
    """Pollen der Station an den Tagen des Users, mit Rauschen (der User wohnt nicht beim Messgerät)."""
    p = breit.loc[station].reindex(tage)
    # Lücken der Station: kurze Lücken interpolieren, längere als 0 (Winter, Ausfall)
    p = p.interpolate(limit=3, limit_area="inside").fillna(0.0)
    faktor = np.exp(rng.normal(0, e["rauschen_pollen"], p.shape))
    return p * faktor


# ---------------------------------------------------------------------------
# Schritt 4: Reiz aus den Pollen
# ---------------------------------------------------------------------------
def _menge(p, art, e) -> np.ndarray:
    """Pollenmenge, die beim User wirkt: Mischung aus heute und gestern (Symptome hinken nach)."""
    heute = p[art]
    gestern = heute.shift(1, freq="D").reindex(heute.index).fillna(0.0)  # nach Datum, nicht nach Zeile
    return ((1 - e["anteil_gestern"]) * heute + e["anteil_gestern"] * gestern).to_numpy()


def _reiz(p, profil, rng, e) -> np.ndarray:
    """Wie stark die Pollen den User an jedem Tag reizen (noch ohne Störungen)."""
    reiz = np.zeros(len(p))
    eigene = {allergie["art"] for allergie in profil}
    for allergie in profil:
        a, empf, schw = allergie["art"], allergie["empfindlichkeit"], allergie["schwelle"]
        reiz += empf * np.maximum(0, np.log1p(_menge(p, a, e)) - np.log1p(schw))
        # Kreuzreaktion: Birkenallergiker reagieren abgeschwächt auf Hasel und Erle
        # (nicht doppelt, falls der User auf Hasel/Erle selbst allergisch ist)
        if e["kreuzreaktion"] and a == "birke":
            for k in ("hasel", "erle"):
                if k not in eigene:
                    reiz += e["kreuz_faktor"] * empf * np.maximum(0, np.log1p(_menge(p, k, e)) - np.log1p(schw))
    return reiz

# ---------------------------------------------------------------------------
# Schritt 5: Störungen
# ---------------------------------------------------------------------------
def _stoerungen(n_tage, rng, e) -> np.ndarray:
    """Alles, was die Symptome verändert und nichts mit Pollen zu tun hat."""
    st = rng.normal(0, e["rauschen_symptome"], n_tage)
    # TODO Schritt 5a: Grundbelastung pro User (manche haben immer ein bisschen Symptome)
    # TODO Schritt 5b: Erkältungen: 0-3 pro Saison, je 3-7 Tage am Stück, +1 bis +2
    # TODO Schritt 5c (optional): Medikamente ab einem zufälligen Tag, dämpfen den Reiz (gehört dann in simuliere)
    return st


# ---------------------------------------------------------------------------
# Schritt 6: auf die Skala 0-3
# ---------------------------------------------------------------------------
def _auf_skala(niveau) -> np.ndarray:
    return np.clip(np.rint(niveau), 0, 3).astype(int)


# ---------------------------------------------------------------------------
# Schritt 7: Fehltage
# ---------------------------------------------------------------------------
def _eingetragen(n_tage, rng, e) -> np.ndarray:
    """True = an diesem Tag hat der User etwas eingetragen."""
    # TODO Schritt 7: zusätzlich Ferien = mehrere Tage am Stück ohne Eintrag
    return rng.random(n_tage) >= e["anteil_fehltage"]


# ---------------------------------------------------------------------------
# Zusammensetzen
# ---------------------------------------------------------------------------
def simuliere(pollen: pd.DataFrame, n_user: int, einstellungen: dict | None = None, seed: int = 0):
    """Erfindet `n_user` User. Rückgabe (symptome, wahrheit), siehe Modul-Beschreibung."""
    e = {**STANDARD, **(einstellungen or {})}
    unbekannt = set(e) - set(STANDARD)
    if unbekannt:
        raise KeyError(f"Unbekannte Einstellungen: {sorted(unbekannt)}")
    if e["unpassend"]:
        # TODO Schritt 8: Variante, die die Annahmen des Schätzers verletzt
        raise NotImplementedError("Variante 'unpassend' ist noch nicht gebaut (Schritt 8).")

    rng = np.random.default_rng(seed)
    breit = pollen.pivot_table(index=["station", "date"], columns="art", values="wert").reindex(columns=POLLEN)
    stationen = sorted(pollen["station"].unique())
    jahre = sorted(pollen["date"].dt.year.unique())
    if e["saisons"] > len(jahre):
        raise ValueError(f"{e['saisons']} Saisons verlangt, Daten haben nur {len(jahre)} Jahre.")

    symptome, wahrheit = [], []
    for uid in range(n_user):
        station = str(rng.choice(stationen))
        start = int(rng.integers(0, len(jahre) - e["saisons"] + 1))
        tage = pd.DatetimeIndex([])
        for j in jahre[start:start + e["saisons"]]:
            tage = tage.append(pd.date_range(f"{j}-{e['saison_von']}", f"{j}-{e['saison_bis']}"))

        profil = _profil(rng, e)
        p = _pollen_des_users(breit, station, tage, rng, e)
        niveau = _reiz(p, profil, rng, e) + _stoerungen(len(tage), rng, e)
        symptom = _auf_skala(niveau)
        da = _eingetragen(len(tage), rng, e)

        symptome.append(pd.DataFrame({"user_id": uid, "station": station, "date": tage[da], "symptom": symptom[da]}))
        if profil:
            wahrheit += [{"user_id": uid, **a} for a in profil]
        else:
            wahrheit.append({"user_id": uid, "art": "keine", "empfindlichkeit": 0.0, "schwelle": np.nan})

    return pd.concat(symptome, ignore_index=True), pd.DataFrame(wahrheit)


# ---------------------------------------------------------------------------
# Schritt 9: Kontrolle der Schnittstelle (vor jedem Pull Request laufen lassen)
# ---------------------------------------------------------------------------
def pruefe(symptome: pd.DataFrame, wahrheit: pd.DataFrame) -> None:
    """Wirft einen Fehler, wenn die Tabellen nicht der Schnittstelle entsprechen; sonst kurze Übersicht."""
    assert list(symptome.columns) == ["user_id", "station", "date", "symptom"], symptome.columns
    assert list(wahrheit.columns) == ["user_id", "art", "empfindlichkeit", "schwelle"], wahrheit.columns
    assert symptome["symptom"].between(0, 3).all() and pd.api.types.is_integer_dtype(symptome["symptom"])
    assert pd.api.types.is_datetime64_any_dtype(symptome["date"])
    assert not symptome.duplicated(["user_id", "date"]).any(), "doppelte Tage"
    assert set(wahrheit["art"]) <= set(POLLEN) | {"keine"}
    assert set(symptome["user_id"]) == set(wahrheit["user_id"]), "User ohne Wahrheit oder umgekehrt"
    print(f"OK: {symptome['user_id'].nunique()} User, {len(symptome)} Einträge")
    print("Symptomwerte (Anteil):", symptome["symptom"].value_counts(normalize=True).sort_index().round(3).to_dict())
    print("Allergien:", wahrheit["art"].value_counts().to_dict())
