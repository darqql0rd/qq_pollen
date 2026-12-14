# Teil B: Schätzer (Melvin) – was gemacht ist

Kurzüberblick für Florian und Denis. Ausführlich: `bericht/methode_schaetzer.md`.

## Dateien

| Datei | Inhalt |
|---|---|
| `qq_pollen/src/symptome_schaetzer.py` | Der Schätzer |
| `qq_pollen/notebooks/09b_schaetzer_test.ipynb` | Tests mit eigenen Testdaten, Grafik, Kontrollen |
| `bericht/methode_schaetzer.md` | Bericht-Abschnitt „Methode“ |
| `bericht/abb_schaetzer_beispiel.png` | Grafik dazu |

## Benutzung

```python
from src.symptome_schaetzer import schaetze

ergebnis = schaetze(symptome_user, pollen)   # EIN User -> 7 Zeilen
```

- `symptome_user`: `user_id, station, date, symptom` (nur dieser User)
- `pollen`: `station, date, art, wert`, z. B. aus `lade_pollen()`
- Ergebnis: `user_id, art, effekt, p_wert, p_korr, erkannt, gruppe`, genau wie in der Schnittstelle

Für viele User:

```python
ergebnis = pd.concat([schaetze(g, pollen) for _, g in symptome.groupby("user_id")], ignore_index=True)
```

Optionale Argumente (Standard nicht ändern, ausser für Experimente):

- `methode="tausch"` (Standard) oder `"verschiebung"` (alte Variante, für den Vergleich im Bericht)
- `n_null=1999`: Anzahl Vergleiche
- `seed=0`: Zufall, pro User verschieden, aber reproduzierbar

## Was der Schätzer macht

1. Pro Art `log(1 + Pollen)`, Mittel aus heute und gestern.
2. Regression Symptom ~ alle 7 Arten gleichzeitig, Koeffizienten ≥ 0 (NNLS). `effekt` = standardisierter Koeffizient.
3. p-Wert: Die Symptome werden 1999-mal gegen Pollen **anderer Stationen und Jahre** gerechnet (zufällig verschoben). Wie oft ist der Effekt dort mindestens so gross wie echt?
4. Holm-Korrektur für 7 Tests -> `p_korr`. `erkannt = p_korr < 0.05 und effekt > 0`.
5. `gruppe`: Arten, deren Pollen beim User zu ähnlich sind (Korrelation > 0.8), z. B. `"hasel/erle"`. Sonst leer.

## Abweichungen von der Anleitung

- **Nicht nur 30–180 Tage verschieben:** gab 30 % Fehlalarme bei Nicht-Allergikern.
- **Pollen anderer Jahre/Stationen statt nur Verschiebung:** Mit nur einer Saison gibt es sonst zu wenige Vergleiche, und nach der Holm-Korrektur wird kaum etwas erkannt (34 % statt 48 % der Allergien).

Beides ist mit Denis abgesprochen.

## Wichtig für die Auswertung (Denis)

- Unter 20 Tagen mit Eintrag: `effekt` = NaN, `p_wert` = 1, nichts erkannt.
- Station des Users = häufigste Station in seinen Zeilen. Für das Experiment Nachbarstation einfach `pollen_von_station()` verwenden, der Schätzer muss nichts wissen.
- Die Nullverteilung braucht die Pollen **aller** Stationen in `pollen`, nicht nur die des Users.
- Laufzeit: ca. 0,14 s pro User (100 User ≈ 14 s).

## Kontrollen (eigene Testdaten und Denis' Platzhalter, nicht Florians Simulator)

- Nicht-Allergiker mit Fehlalarm: 3,5 % (600 User)
- Echte Allergien erkannt: 48 % bei 1 Saison, 73 % bei 2, 85 % bei 3 Saisons
- Grenze: Bei 2 Tagen Verzögerung (Variante „unpassend“) wird kaum etwas erkannt
