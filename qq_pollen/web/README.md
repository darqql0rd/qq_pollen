# Website von QQ Pollen

**Online:** https://darqql0rd.github.io/qq_pollen/

> **Hinweis:** Diese Website ist nur eine **Beispiel-Website** für unser Studienprojekt im Modul
> *Machine Learning und Wissensbasierte Systeme* (FHNW, 2026). Sie ist **kein offizielles Angebot**,
> weder von MeteoSchweiz noch von einer anderen Stelle. Die angezeigten Pollenstufen sind Vorhersagen
> unserer eigenen Modelle und können falsch sein. Die Einschätzung aus dem Tagebuch sagt **nicht verbindlich**,
> ob jemand eine Pollenallergie hat oder nicht. Sie ist **keine Diagnose** und ersetzt keinen Allergietest
> beim Arzt. Bei Beschwerden bitte ärztlich abklären lassen.

## Was die Website zeigt

Die Seite stellt die App QQ Pollen vor, so wie sie aussehen könnte:

- **Heute:** die Pollenstufe (keine bis sehr stark) für 7 Pollenarten an 15 Messstationen von MeteoSchweiz,
  mit dem Verlauf der letzten Tage.
- **Tagebuch:** einmal am Tag eintragen, wie stark die Beschwerden sind (0 bis 3).
- **Einschätzung:** aus Tagebuch und gemessenen Pollen ein Hinweis, zu welchen Pollenarten die Beschwerden passen.
- **Methode und Test 2026:** wie die Vorhersage entsteht (Pollenmessungen und Wetterprognose, ein Modell pro Art)
  und wie gut sie im Test war.
- **Werbefilm** und **Fragen** zu QQ Pollen.

## Technik

Statische Seite ohne Build-Schritt. Sie zeigt die App (`../ui/index.html`) im Telefon und im App-Fenster,
das Tagebuch, die Einschätzung, die Methode, den Test 2026 und den Werbefilm (`../brag-output/brag.mp4`).

- **Online:** über GitHub Pages, siehe `.github/workflows/pages.yml` (veröffentlicht bei jedem Push auf `master`,
  der `qq_pollen/web`, `qq_pollen/ui` oder `qq_pollen/brag-output` ändert).
  Einmalig nötig: im Repo unter **Settings → Pages → Source** „GitHub Actions“ wählen.
- **Lokal:** `start.bat` doppelklicken, dann http://localhost:8765/web/ (Fenster offen lassen).
  Oder `index.html` doppelklicken: geht auch, nur ohne Animationen und Handy-Menü.

## Dateien

| Datei | Inhalt |
|---|---|
| `index.html` | Inhalt der Seite |
| `pollen.css` | Telefon, App-Fenster, Tagebuch, Einschätzung, Tabelle |
| `pollen.js` | liest `../ui/daten.js` (`window.QQ_DATEN`) und zeichnet alles, dazu die Hummel |
| `assets/` | die benutzten Teile des Design-Systems des Skills `design-taste-frontend` (nicht von Hand ändern) |
| `img/`, `credits.html` | zwei Platzhalter-Fotos aus Wikimedia Commons und ihr Nachweis |

## Daten aktualisieren

Die Seite liest dieselbe Datei wie die App. Neue Daten: `ui/daten_exportieren.py` laufen lassen, committen, pushen.
An der Website muss dafür nichts geändert werden. Fest im Text von `index.html` stehen nur die Testwerte 2026
(aus `PROJEKTSTAND.txt`, Abschnitt 9) und die Sätze zur Methode.

## Gestaltung

Farben, Schrift (Schibsted Grotesk), Logo, Hummel und Texte kommen aus der App und dem Werbefilm.
Die Stufenfarben `--l0` bis `--l4` und die Tagebuchfarben `--s0` bis `--s3` in `pollen.css` sind dieselben wie in der App.
