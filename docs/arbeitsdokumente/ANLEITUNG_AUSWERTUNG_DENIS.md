# Anleitung Teil C: Daten und Auswertung (Denis)

Branch: **`auswertung`** · Dateien: **`qq_pollen/src/symptome_daten.py`**, **`qq_pollen/src/symptome_bewertung.py`**, **`qq_pollen/notebooks/09_symptome.ipynb`** · Bericht: **Ergebnisse** · Du prüfst die Pull Requests von **Florian**.

## Deine Aufgabe in einem Satz
Du stellst die Pollendaten für alle bereit und prüfst am Schluss, wie gut der Schätzer die erfundenen Allergien wiederfindet und unter welchen Bedingungen er versagt.

**Du bekommst:** `ergebnis` (von Melvin) und `wahrheit` (von Florian).
**Du lieferst:** `lade_pollen()` an alle, Kennzahlen, Grafiken und das Notebook `09_symptome.ipynb`.

## Vorgehen

### 1. Pollentabelle zuerst (Tag 1, ca. 1 Std.)
In `src/symptome_daten.py`:
```python
def lade_pollen(jahre=(2024, 2025, 2026)) -> pd.DataFrame:
    # liest data/processed/pollen_wetter_daily.parquet (aus Notebook 01)
    # Spalten dort: station, date, erle, hasel, birke, esche, buche, eiche, graeser, ... (Wetter)
    # -> nur die gewünschten Jahre, nur die 7 Arten, ins lange Format:
    #    station, date, art, wert   (Tage ohne Messung weglassen)
```
Den Pfad relativ zur Datei bestimmen (`Path(__file__).parent.parent / "data" / ...`), damit es aus jedem Ordner funktioniert. Sofort Pull Request auf `master`, Melvin als Reviewer.

Dazu für das Experiment "Nachbarstation": `naechste_station(station)`. Koordinaten und Höhe aus `data/raw/meta/ogd-pollen_meta_stations.csv`. Regel: alle anderen Stationen im Umkreis von 30 km, davon die mit der kleinsten Höhendifferenz, sonst die nächste. Vergleichen mit der Nachbar-Logik in `07_ohne_station.ipynb`.

### 2. Bewertung
In `src/symptome_bewertung.py`, `bewerte(ergebnis, wahrheit) -> dict`:
- **Treffer:** Anteil der echten Allergien, die erkannt wurden, gesamt und pro Art.
- **Fehlalarme:** Anteil der erkannten Arten, die keine echte Allergie sind. Zusätzlich: Anteil der Nicht-Allergiker, bei denen irgendetwas erkannt wurde.
- **Ganz richtig:** Anteil der User, bei denen genau die richtigen Arten erkannt wurden.
- **Gruppen:** Erkennt Melvin z. B. `"hasel/erle"` und die Allergie ist Hasel, zählt das als "Treffer in der Gruppe". Separat ausweisen, nicht mit den exakten Treffern vermischen. Regel mit Melvin absprechen.
- **Kreuzreaktion:** Wie werten, wenn ein Birkenallergiker auch bei Hasel erkannt wird? Mit Florian absprechen.

### 3. Messlatte
Eine ganz einfache Methode zum Vergleich, z. B. pro Art die Korrelation zwischen Symptomen und Pollen. Erkannt, wenn sie über einer festen Grenze liegt (die Grenze so wählen, dass bei Nicht-Allergikern etwa 5 % Fehlalarme entstehen). Nur wenn Melvins Methode deutlich besser ist, lohnt sich der Aufwand. Das gehört in den Bericht.

### 4. Experimente im Notebook `09_symptome.ipynb`
Immer mit festem `seed`, Vorschlag je 500 User:
1. **Hauptfall:** eine Saison, Standardeinstellungen.
2. **Anzahl Eintragstage:** nur die ersten 30 / 60 / 90 / alle Tage verwenden. Ab wann ist die Aussage brauchbar?
3. **Saisons:** 1 / 2 / 3.
4. **Rauschen und Fehltage:** wenig / mittel / viel.
5. **Nachbarstation:** Der Schätzer bekommt die Pollen von `naechste_station()`.
6. **Kreuzreaktion** an / aus.
7. **Unpassende Simulation** (Florians Variante `unpassend`): Wie stark bricht die Methode ein, wenn die Annahmen nicht stimmen?

Experimente nur über `einstellungen` steuern, nie in Florians oder Melvins Code eingreifen.

### 5. Grafiken
- Treffer und Fehlalarme pro Art (Balken), Melvins Methode gegen die Messlatte.
- Treffer gegen die Anzahl Eintragstage (Linie).
- Eine Tabelle mit allen Experimenten.

### 6. Kontrollen
- Mit einem kleinen Beispiel von Hand nachrechnen, ob `bewerte()` richtig zählt.
- Fehlalarme bei Nicht-Allergikern um 5 %? Wenn deutlich mehr: Melvin informieren.

### 7. Bericht: Abschnitt "Ergebnisse"
- Hauptfall in einem Satz ("Bei einer Saison wird eine Birkenallergie in X % der Fälle erkannt, bei Y % Fehlalarmen").
- Wo es gut funktioniert und wo nicht (z. B. Hasel/Erle, wenige Tage, unpassende Simulation).
- Vergleich mit der Messlatte.
- Ehrlich festhalten: Alles gilt nur unter den Annahmen der Simulation.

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
