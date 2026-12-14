# QQ Pollen – Pollenflug-Vorhersage Schweiz

Projekt im Modul **Machine Learning und Wissensbasierte Systeme** (FHNW, BAI, 2026) · Dozent: Manuel Renold
Team: Denis, Melvin, Florian

**Website:** https://darqql0rd.github.io/qq_pollen/ · **Bericht:** [`bericht/QQ_Pollen_Projektbericht.docx`](bericht/QQ_Pollen_Projektbericht.docx)

---

## Worum es geht

1. **Pollenvorhersage (Machine Learning).** Jeden Morgen die Belastungsstufe des Tages (keine, schwach, mässig,
   stark, sehr stark nach der offiziellen Skala von MeteoSchweiz) für 7 Pollenarten an 15 Messstationen.
   Eingaben: Pollen der Vortage, gemessenes Wetter bis gestern, Wetterprognose für heute.
   Modell: ein XGBoost-Klassifikator pro Art, verglichen mit der Persistenz «heute = gestern».
2. **Allergie-Einschätzung aus Symptomen (Statistik).** Wer seine Allergien nicht kennt, trägt täglich Beschwerden
   (0–3) ein. Ein Schätzer prüft pro Pollenart, ob die Beschwerden zu den gemessenen Pollen passen
   (Regression mit nicht-negativen Koeffizienten, Permutationstest, Holm-Korrektur). Ohne echte Nutzerdaten wird
   das Verfahren mit simulierten Tagebüchern bewertet. Ergebnis ist ein Hinweis, **keine Diagnose**.

Dazu eine Handy-Web-App (`qq_pollen/ui/`), die Website und ein kurzer Werbefilm.

## Ergebnis Pollenvorhersage (Test 2026, mit echten Wetterprognosen)

Der Test wurde pro Art **einmal** gerechnet; Modelle und Messlatten sind danach eingefroren.
Kriterium F1 macro; bei fast leeren Stufen zählen nur Stufen mit mindestens 20 Tagen (`f1_macro_n20`, festgelegt
vor den betroffenen Tests).

| Art | Kriterium | Persistenz | Modell | Ergebnis | Recall stark+ Modell (Persistenz) |
|---|---|---|---|---|---|
| Hasel | f1_macro_n20 | 0.510 | 0.540 | bestanden | 0.73 (0.53) |
| Erle | f1_macro_n20 | 0.528 | 0.592 | bestanden | 0.81 (0.62) |
| Esche | f1_macro_n20 | 0.613 | 0.661 | bestanden | 0.91 (0.56) |
| Birke | f1_macro | 0.709 | 0.751 | bestanden | 0.90 (0.80) |
| Buche | f1_macro_n20 | 0.696 | 0.681 | nicht bestanden | 0.83 (0.69) |
| Eiche | f1_macro_n20 | 0.682 | 0.587 | nicht bestanden | 0.90 (0.79) |
| Gräser | f1_macro | 0.714 | 0.562 | nicht bestanden | 0.88 (0.79) |

Bei allen 7 Arten erkennt das Modell deutlich mehr starke Tage als die Persistenz. Buche, Eiche und Gräser
verlieren vor allem in der Stufe «keine». Quelle: `qq_pollen/ergebnisse/<art>/test_2026.csv` und
`messlatte_persistenz*.csv`; Herleitung in `qq_pollen/PROJEKTSTAND.txt`.

## Ergebnis Allergie-Einschätzung (Simulation, Notebook 09)

Je 500 simulierte User (Simulator `src/symptome_sim.py`, Schätzer `src/symptome_schaetzer.py`). Mit einer Saison
erkennt der Schätzer 23 % der echten Allergien, mit drei Saisons 59 %. Nur gut ein Viertel seiner Erkennungen ist
falsch (einfache Korrelation als Messlatte: über die Hälfte). Reagieren die Beschwerden erst nach mehreren Tagen
(Variante «unpassend»), findet er kaum noch etwas (4 %). Details in Kapitel 5 des Berichts.

## Aufbau des Repos

```
README.md                 dieser Überblick
ANLEITUNG.txt             Installation und Ausführen Schritt für Schritt (Windows/macOS)
requirements.txt          feste Paketversionen (Python 3.14)
bericht/                  Projektbericht, Methodenteil des Schätzers mit Grafik
docs/arbeitsdokumente/    interne Anleitungen und Notizen aus der Teamarbeit (Nachvollziehbarkeit)
qq_pollen/
  PROJEKTSTAND.txt        Logbuch der Pollenvorhersage: Entscheidungen, Zahlen, Lehren
  notebooks/              01–08 Pollenvorhersage, 09/09b Allergie-Einschätzung
  src/                    gemeinsamer Code (Konfiguration, Merkmale, Bewertung, Prognosen, Symptome)
  features_bauen.py       Feature-Tabellen aller Arten (führt Notebook 03 pro Art aus)
  modelle_trainieren.py   endgültige Modelle trainieren, mit Kontrolle gegen den Test
  tageslauf.py            tägliche Vorhersage mit Live-Daten von MeteoSchweiz und Open-Meteo
  modelle/                trainierte Modelle (XGBoost, eingefroren) und info.json
  ergebnisse/             Messlatten, Experimente und Testergebnisse pro Art
  ui/                     App-Oberfläche (ein HTML-File) und Datenexport
  web/                    Website, veröffentlicht über GitHub Pages
  brag-output/            Werbefilm
```

### Notebooks

| Notebook | Inhalt |
|---|---|
| `01_daten_laden` | Rohdaten von MeteoSchweiz laden und zusammenführen |
| `01b_prognosen_laden` | archivierte Wetterprognosen von Open-Meteo laden und prüfen |
| `02_eda` | explorative Datenanalyse |
| `03_features` | Merkmale, Ziel, Split (wird von `features_bauen.py` pro Art ausgeführt, daher ohne gespeicherte Ausgaben) |
| `04_modell` | Phase 1: Kreuzvalidierung über 6 Prüfjahre, Random Forest vs. XGBoost |
| `05_modell_prognose` | Phase 2: Bewertung mit echten Prognosen, Varianten, Feinschliff auf Validation, Test Birke |
| `06_alle_arten` | Phase 3: dasselbe Verfahren für alle 7 Arten |
| `07_ohne_station` | Phase 4: Orte ohne Pollenstation (Leave-one-station-out) |
| `08_pruefe_daten` | wann die Live-Daten am Morgen verfügbar sind |
| `09a_sim_test` | Kontrolle der Simulator-Schnittstelle (200 simulierte User) |
| `09_symptome` | Allergie-Einschätzung: Auswertung mit Simulator, Schätzer und Messlatte |
| `09b_schaetzer_test` | Kontrollen des Schätzers mit eigenen Testdaten |

## Ausführen

Kurzfassung (Details und Fehlerbehebung in [`ANLEITUNG.txt`](ANLEITUNG.txt)):

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Dann die Notebooks in der Reihenfolge 01 → 01b → 02 → … → 07 ausführen (vor 06 einmal `features_bauen.py`).
Die Rohdaten sind nicht im Repo; Notebook 01 lädt sie direkt bei MeteoSchweiz. Für 09/09b reicht Notebook 01.

## Methodische Leitplanken

- **Split:** Train bis 2024, Validation 2025, Test 2026. Feinschliff nur auf Validation, Test einmal pro Art.
- **Vorhersage-Situation wie im Betrieb:** Am Morgen sind nur Pollen bis gestern bekannt; das Wetter des Tages
  kommt in der Bewertung aus der damals verfügbaren Prognose, nicht aus der späteren Messung.
- **Messlatte:** Persistenz «heute = gestern», pro Art vor dem Modell festgelegt und eingefroren.
- **Kontrollen im Code:** `modelle_trainieren.py` bricht ab, wenn das gespeicherte Modell nicht genau das Testergebnis
  aus Notebook 06 reproduziert.

## Grenzen

- Die Allergie-Einschätzung ist nur mit simulierten Daten bewertet; die Zahlen gelten nur unter den Annahmen der
  Simulation. Sie ersetzt keine ärztliche Abklärung.
- MeteoSchweiz misst seit 2023 automatisch statt von Hand; die Stufe «keine» ist dadurch vor und nach 2023 nicht
  ganz vergleichbar.
- Archivierte Wetterprognosen gibt es erst ab 2024, daher nur ein Validierungsjahr.

## Datenquellen

MeteoSchweiz Open Data (Pollen, Wetter) und Open-Meteo (archivierte Wetterprognosen), beide Lizenz CC BY 4.0.
Fotos der Website: Wikimedia Commons, Nachweis in `qq_pollen/web/credits.html`.
