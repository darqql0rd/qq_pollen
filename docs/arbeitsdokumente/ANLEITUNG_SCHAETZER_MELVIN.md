# Anleitung Teil B: Schätzer (Melvin)

Branch: **`schaetzer`** · Datei: **`qq_pollen/src/symptome_schaetzer.py`** · Bericht: **Methode** · Du prüfst die Pull Requests von **Denis**.

## Deine Aufgabe in einem Satz
Du bekommst die Symptome **eines** Users und die Pollen und findest heraus, zu welchen der 7 Pollenarten seine Symptome passen, ohne seine wahre Allergie zu kennen.

**Du bekommst:** `symptome` eines Users (von Florian) und `pollen` (von Denis).
**Du lieferst:** `ergebnis` an Denis, über `schaetze(symptome_user, pollen)`: 7 Zeilen, eine pro Art.

## Vorgehen

### 1. Zum Start
Bis Florians Platzhalter da ist, machst du dir eigene Testdaten: ein User, Symptome = Birkenpollen skaliert + Rauschen. Danach testest du mit dem Platzhalter. Ausprobieren in `qq_pollen/notebooks/09b_schaetzer_test.ipynb`.

### 2. Daten zusammenführen
- Pollen der Station des Users holen, nur die Tage, an denen er etwas eingetragen hat.
- Pro Art ein Merkmal: `log(1 + Pollen)`. Weil Symptome etwas nachhinken, Vorschlag: Mittel aus heute und gestern. Das ergibt **7 Merkmale** statt 14 (heute und gestern getrennt wären sehr ähnlich und würden die Regression unruhig machen).

### 3. Regression über alle 7 Arten gleichzeitig
- Symptom ~ 7 Merkmale + Konstante. Alle Arten **gleichzeitig**, damit eine Art, die nur zufällig gleichzeitig blüht, nicht den Zusammenhang einer anderen bekommt.
- Vorschlag: Koeffizienten **nicht negativ** (`scipy.optimize.nnls`). Pollen können Symptome nur verstärken. Das macht das Ergebnis stabiler.
- `effekt` = Koeffizient der Art (gerne standardisiert, damit Arten vergleichbar sind).

### 4. Permutationstest für den p-Wert
Frage: Ist der Effekt grösser, als man durch Zufall erwarten würde?
- **Nicht einfach die Tage mischen.** Symptome und Pollen hängen von Tag zu Tag zusammen, gemischt wäre der Test viel zu optimistisch.
- Stattdessen die Symptomreihe **als Block zirkulär verschieben** (z. B. um 30 bis 180 Tage, am Ende wieder vorne anhängen) und jedes Mal die Regression neu rechnen. Dabei bleibt die Abhängigkeit zwischen den Tagen erhalten.
- Ca. 999 Verschiebungen. `p_wert = (1 + Anzahl Verschiebungen mit Effekt ≥ echtem Effekt) / (1 + 999)`.
- Bei Usern mit mehreren Saisons: nur innerhalb einer Saison verschieben oder ganze Jahre tauschen.
- Tempo: Denis rechnet Hunderte User. Alle Verschiebungen auf einmal als Matrix rechnen (`numpy.linalg.lstsq` mit mehreren Zielspalten), nicht in einer Python-Schleife.

### 5. Korrektur für 7 Tests
Wer 7 Arten testet, findet öfter zufällig etwas. Vorschlag: Holm-Korrektur (einfach selbst zu programmieren) oder `scipy.stats.false_discovery_control`. Ergebnis in `p_korr`. `erkannt = p_korr < 0.05 und effekt > 0`.

### 6. Arten, die sich nicht trennen lassen
Hasel und Erle blühen fast gleichzeitig, Esche und Birke oft auch. Wenn die Pollenreihen zweier Arten in der Saison des Users sehr ähnlich sind (Vorschlag: Korrelation > 0.8), bekommen beide in `gruppe` denselben Eintrag, z. B. `"hasel/erle"`. Das heisst: "passt zu einer dieser Arten, welche ist unklar". Mit Denis absprechen, wie er das wertet.

### 7. Kontrollen, bevor du den Pull Request stellst
- **Nicht-Allergiker:** Bei Usern ohne Allergie sollten die p-Werte gleichmässig zwischen 0 und 1 liegen, und höchstens etwa 5 % sollten etwas "erkannt" haben. Das ist die wichtigste Kontrolle.
- User mit klarer Birkenallergie und vielen Tagen: Birke wird erkannt.
- Genau 7 Zeilen pro User, Spalten wie in der Schnittstelle.
- Laufzeit für 100 User notieren.

### 8. Wichtig für einen ehrlichen Test
Du siehst die `wahrheit` nie. Und sprich mit Florian nur über die Schnittstelle, nicht darüber, wie er simuliert. Wenn du die Simulation kennst, baust du (auch unbewusst) einen Schätzer, der genau dazu passt.

### 9. Bericht: Abschnitt "Methode"
- Warum Regression über alle Arten gleichzeitig.
- Warum Blockverschiebung statt Mischen.
- Warum die Korrektur für 7 Tests und die Gruppen.
- Eine Grafik für einen Beispiel-User: Effekt pro Art und die Verteilung aus dem Permutationstest.

Aufwand: ca. 1,5 Tage.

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
