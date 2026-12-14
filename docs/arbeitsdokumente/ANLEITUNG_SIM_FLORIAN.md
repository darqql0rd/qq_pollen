# Anleitung Teil A: Simulator (Florian)

Branch: **`sim`** · Datei: **`qq_pollen/src/symptome_sim.py`** · Bericht: **Simulation und Annahmen** · Du prüfst die Pull Requests von **Melvin**.

## Deine Aufgabe in einem Satz
Du erfindest User mit einer festgelegten Allergie und berechnest, welche Symptome sie an jedem Tag in ihre App eintragen würden. Je realistischer, desto aussagekräftiger ist am Schluss der ganze Test.

**Du bekommst:** die Tabelle `pollen` (von Denis, `lade_pollen()`).
**Du lieferst:** `symptome` an Melvin und `wahrheit` an Denis, über `simuliere(pollen, n_user, einstellungen=None, seed=0)`.

## Vorgehen

### 1. Platzhalter zuerst (Tag 1, ca. 1 Std.)
Melvin und Denis brauchen sofort Daten zum Testen. Baue zuerst eine ganz einfache Version, die schon **genau die richtigen Spalten** liefert:
- jeder User: zufällige Station, Saison 2025, Allergie nur auf Birke
- Symptom = `log(1 + Birkenpollen)` passend auf 0–3 skaliert, plus etwas Rauschen, gerundet
- `wahrheit`: eine Zeile `art = "birke"`

Pull Request auf `master` stellen und Denis als Reviewer eintragen. Falls `lade_pollen()` noch fehlt, liest du für den Platzhalter `data/processed/pollen_wetter_daily.parquet` selbst ein (Spalten `station, date` und eine Spalte pro Art).

### 2. Den richtigen Simulator bauen
Für jeden User würfelst du (alles mit `numpy.random.default_rng(seed)`, damit es reproduzierbar ist):
1. **Station und Saison:** Station zufällig, Jahr aus 2024–2026, nur Tage 1.1.–31.7.
2. **Allergien:** ein Teil der User ohne Allergie (Vorschlag 20 %), sonst 1 Art (Vorschlag 60 %) oder 2 Arten (20 %). Häufige Arten wie Gräser und Birke dürfen öfter vorkommen.
3. **Pro Allergie:** eine `schwelle`, also ab wie vielen Pollen/m³ Symptome kommen (Vorschlag: zwischen der Grenze "mässig" und "stark" aus `THRESHOLDS` in `src/config.py`), und eine `empfindlichkeit`, also wie stark die Symptome dann steigen.
4. **Pollen des Users:** Pollen der Station × zufälliger Faktor pro Tag (Rauschen, z. B. lognormal). Der User wohnt nicht genau beim Messgerät.
5. **Reiz pro Tag:** Summe über seine Allergien von `empfindlichkeit × max(0, log(1+P) − log(1+schwelle))`, wobei P eine Mischung aus heute und gestern ist (Symptome hinken etwas nach).
6. **Störungen:** eine Grundbelastung, zufälliges Rauschen, Erkältungen (einige Tage am Stück mit +1 bis +2), optional Medikamente (dämpfen die Symptome ab einem bestimmten Tag).
7. **Auf 0–3 umrechnen:** runden und begrenzen.
8. **Fehltage:** Ein Teil der Tage wird nicht eingetragen, gerne auch mehrere am Stück (Ferien). Diese Tage löschst du aus `symptome`.

Alle Zahlen (Anteile, Rauschen, Wahrscheinlichkeiten) kommen in ein Dictionary `STANDARD` oben in der Datei. `einstellungen` überschreibt einzelne Werte davon.

### 3. Varianten für die Experimente von Denis
Als Schalter in `einstellungen`:
- `saisons`: 1, 2 oder 3 Saisons pro User
- `anteil_fehltage`, `rauschen_pollen`, `rauschen_symptome`
- `kreuzreaktion`: Ein Birkenallergiker reagiert abgeschwächt auch auf Hasel und Erle. In `wahrheit` steht trotzdem nur die echte Allergie (mit Denis absprechen, wie er das wertet).
- **`unpassend`:** Symptome hängen anders von den Pollen ab, als der Schätzer annimmt, z. B. 2 Tage Verzögerung oder Symptome, die über die Saison schwächer werden. Diese Variante ist wichtig. Sie zeigt, ob die Methode auch funktioniert, wenn die Welt nicht genau so ist wie unser Modell.

### 4. Kontrollen, bevor du den Pull Request stellst
- Grafik für 2–3 User: Symptome und Pollen der Allergie-Art übereinander. Sieht das plausibel aus?
- Verteilung der Symptomwerte: nicht fast nur 0 und nicht fast nur 3.
- Gleicher `seed` gibt exakt dieselben Daten.
- Spalten und Datentypen genau wie in der Schnittstelle, kein `symptom` ausserhalb 0–3.

Ausprobieren in einem eigenen Notebook `qq_pollen/notebooks/09a_sim_test.ipynb`.

### 5. Wichtig für einen ehrlichen Test
Sprich mit Melvin über die **Schnittstelle**, aber nicht darüber, **wie** sein Schätzer rechnet und wie du simulierst. Sonst baut ihr unbewusst zwei Teile, die perfekt zueinander passen, und der Test sagt nichts mehr aus.

### 6. Bericht: Abschnitt "Simulation und Annahmen"
- Welche Annahmen du triffst, mit Begründung und Zahlen (die Werte aus `STANDARD`).
- Wo die Simulation sicher unrealistisch ist (andere Auslöser wie Hausstaub, Tiere, Wetter; echte Menschen tragen unregelmässiger ein).
- Eine Grafik mit 2–3 Beispiel-Usern.

Aufwand: ca. 1–1,5 Tage.

---

## Worum es geht (für alle gleich)

Ein User trägt jeden Tag ein, wie stark seine Allergie-Symptome sind (0 = keine, 1 = leicht, 2 = mittel, 3 = stark). Wir wollen herausfinden, ob man daraus erkennen kann, **auf welche der 7 Pollenarten** er reagiert. Echte Daten gibt es nicht. Darum **erfinden** wir User mit einer Allergie, die wir festlegen, lassen sie auf den echten Pollendaten 2024–2026 Symptome haben und prüfen, ob unsere Methode die Allergie wiederfindet. Das Ergebnis ist ein Hinweis, keine Diagnose.

```
Pollen ──► Simulator (Florian) ──► Symptome ──► Schätzer (Melvin) ──► Ergebnis ──┐
   │                 └───────────► Wahrheit ──────────────────────────────────────┼─► Auswertung (Denis)
   └─────────────────────────────────────────► Schätzer (Melvin)                  │
```

**Die Wahrheit geht nie an den Schätzer.** Sonst wäre die Prüfung wertlos, wie ein Test, bei dem man die Lösungen mitgibt.

### Bereits beschlossen
- **Skala:** ein Symptomwert 0–3 pro Tag (nicht getrennt nach Nase, Augen, Atmung).
- **Station:** Hauptfall: Symptome und Schätzer nutzen dieselbe Station, auf die Pollen des Users kommt etwas Rauschen. Experiment: Der Schätzer bekommt die Nachbarstation.
- **Zeitraum:** Hauptfall eine Saison pro User. Experiment: 2 und 3 Saisons.
- **Saison:** Vorschlag 1. Januar bis 31. Juli eines Jahres (Hasel bis Gräser). Beim Kickoff bestätigen.

### Schnittstellen (beim Kickoff bestätigen, danach nur nach Absprache ändern)
Spaltennamen wie im übrigen Projekt: `station` mit den Pollen-Stationskürzeln (`PBE`, `PZH`, …), `date` als Datum, Artnamen wie in `src/config.py` (`hasel, erle, esche, birke, buche, eiche, graeser`).

| Tabelle | Spalten | Festlegungen | von → an |
|---|---|---|---|
| `pollen` | `station, date, art, wert` | Tagesmittel Pollen/m³, 2024–2026, Tage ohne Messung fehlen | Denis → alle |
| `symptome` | `user_id, station, date, symptom` | Ganzzahl 0–3; Tag ohne Eintrag = keine Zeile | Florian → Melvin |
| `wahrheit` | `user_id, art, empfindlichkeit, schwelle` | eine Zeile pro Allergie; Nicht-Allergiker: eine Zeile mit `art = "keine"` | Florian → Denis |
| `ergebnis` | `user_id, art, effekt, p_wert, p_korr, erkannt, gruppe` | 7 Zeilen pro User; `erkannt` True/False; `gruppe` z. B. `"hasel/erle"` wenn nicht trennbar, sonst leer | Melvin → Denis |

```python
# src/symptome_daten.py      (Denis)
def lade_pollen(jahre=(2024, 2025, 2026)) -> pd.DataFrame            # Tabelle pollen
# src/symptome_sim.py        (Florian)
def simuliere(pollen, n_user, einstellungen=None, seed=0) -> tuple[pd.DataFrame, pd.DataFrame]  # symptome, wahrheit
# src/symptome_schaetzer.py  (Melvin)
def schaetze(symptome_user, pollen) -> pd.DataFrame                   # ergebnis für EINEN User
# src/symptome_bewertung.py  (Denis)
def bewerte(ergebnis, wahrheit) -> dict                              # Kennzahlen
```
`einstellungen` ist ein Dictionary mit Standardwerten (z. B. Rauschen, Anteil Fehltage, Kreuzreaktion ja/nein, Anzahl Saisons). Wer nichts angibt, bekommt den Hauptfall. So kann Denis die Experimente steuern, ohne Florians Code zu ändern.

### Reihenfolge, damit niemand warten muss
1. **Tag 1:** Denis liefert `lade_pollen()`, Florian einen **einfachen Platzhalter-Simulator** (alle User haben Birkenallergie, Symptome = Birkenpollen + Rauschen). Beides sofort per Pull Request auf `master`.
2. **Danach parallel:** Florian baut den richtigen Simulator, Melvin den Schätzer, Denis die Bewertung und das Notebook. Getestet wird jeweils mit dem Platzhalter.
3. **Zusammenführen:** gemeinsamer Termin, alles zusammenstecken, Ergebnisse anschauen, Bericht verteilen.

### Regeln für Git (Details in `ANLEITUNG.txt`, Abschnitt 6)
- Nur auf dem eigenen Branch arbeiten, nie direkt auf `master`.
- Auf `master` nur per Pull Request. **Review im Kreis:** Florian prüft Melvin, Melvin prüft Denis, Denis prüft Florian.
- Ein Notebook gehört genau einer Person. `09_symptome.ipynb` gehört Denis; zum Ausprobieren eigene Notebooks wie `09a_…` (Florian) oder `09b_…` (Melvin).
- An den Modellen, `ergebnisse/` und den Notebooks 04–07 nichts ändern (Test 2026 ist eingefroren).
- Vor dem Arbeiten den neuesten Stand holen: `git checkout master`, `git pull`, zurück auf den eigenen Branch, `git merge master`.

### Einrichten (einmalig)
1. `ANLEITUNG.txt` Abschnitte 1–4 durchgehen (Python 3.14, `.venv`, `requirements.txt`).
2. `qq_pollen/notebooks/01_daten_laden.ipynb` ausführen. Mehr Notebooks braucht es für diesen Teil nicht.
3. Den eigenen Branch holen: `git fetch` und dann `git checkout <branch>`.
