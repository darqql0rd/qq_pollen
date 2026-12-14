# Methode: Schätzer (Teil B, Melvin)

Der Schätzer bekommt die Symptome **eines** Users und die Pollen seiner Station und entscheidet für jede der 7 Pollenarten, ob die Symptome zu ihr passen. Die wahre Allergie kennt er nicht. Code: `qq_pollen/src/symptome_schaetzer.py`, Funktion `schaetze(symptome_user, pollen)`.

## 1. Merkmale

Pro Art und Tag wird `log(1 + Pollen/m³)` gerechnet. Der Logarithmus dämpft die sehr hohen Spitzentage, an denen die Symptome ohnehin nicht mehr weiter steigen (Skala 0 bis 3). Weil Symptome den Pollen etwas nachhinken, nehmen wir das Mittel aus heute und gestern. So entsteht **ein Merkmal pro Art, also 7 Merkmale**. Heute und gestern getrennt (14 Merkmale) wären fast gleich und würden die Regression unruhig machen. Verwendet werden nur Tage, an denen der User etwas eingetragen hat.

## 2. Regression über alle Arten gleichzeitig

Für jeden User rechnen wir eine Regression

> Symptom = Konstante + b₁·Hasel + b₂·Erle + … + b₇·Gräser

mit **allen 7 Arten in einem Modell**. Grund: Viele Arten blühen gleichzeitig (Hasel und Erle im Februar, Esche und Birke im April). Würde man jede Art einzeln prüfen, bekäme eine Art, die nur zufällig zur selben Zeit blüht, den Zusammenhang der eigentlichen Allergie ab. Im gemeinsamen Modell muss sich jede Art gegen die anderen durchsetzen.

Die Koeffizienten dürfen **nicht negativ** sein (`scipy.optimize.nnls`). Pollen können Symptome nur verstärken, nicht lindern. Das macht das Ergebnis stabiler, gerade bei Arten, die stark zusammenhängen. Die Merkmale werden vorher standardisiert. Der **`effekt`** ist darum der Anstieg des Symptoms pro Standardabweichung des Merkmals und zwischen den Arten vergleichbar.

## 3. p-Wert: Vergleich mit Pollen, die nichts mit dem User zu tun haben

Frage: Ist der Effekt grösser, als man durch Zufall erwarten würde? Dafür braucht es eine Verteilung des Effekts „ohne Allergie“ (Nullverteilung).

**Warum nicht einfach die Tage mischen?** Symptome und Pollen hängen von Tag zu Tag zusammen. Ein schlechter Tag kommt selten allein, und die Pollen steigen und fallen über Wochen. Werden die Tage zufällig gemischt, geht dieser Zusammenhang verloren, und der Test wird viel zu optimistisch: Er findet Allergien, wo keine sind.

**Erster Ansatz: Blockverschiebung.** Die Symptomreihe wird als Block zirkulär verschoben (am Ende wieder vorne angehängt) und die Regression jedes Mal neu gerechnet. Dabei bleibt die Abhängigkeit zwischen den Tagen erhalten. Zwei Erkenntnisse aus den Tests:

- Nur grosse Verschiebungen zu nehmen (z. B. 30 bis 180 Tage, wie zuerst geplant), macht den Test zu optimistisch. Die echte Reihe wird dann nicht mehr mit ihren ähnlichen, leicht verschobenen Nachbarn verglichen. Bei Nicht-Allergikern gab das 30 % Fehlalarme statt 5 %. Werden **alle** Verschiebungen genommen, stimmt es wieder (4,5 %).
- Mit einer Saison (ca. 150 Tage mit Eintrag) gibt es nur so viele Verschiebungen wie Tage. Der kleinste mögliche p-Wert ist dann 1/150. Nach der Korrektur für 7 Tests (Abschnitt 4) bleibt kaum Spielraum, und viele echte Allergien werden verpasst.

**Gewählter Ansatz: Pollen anderer Jahre und Stationen.** Die Symptome des Users bleiben unverändert. Stattdessen werden sie gegen die Pollenreihen **anderer Stationen und anderer Jahre** gerechnet (2024 bis 2026, 15 Stationen, ohne die eigene Station im eigenen Jahr), jeweils zusätzlich zufällig zirkulär verschoben. Diese Pollen haben mit dem User nichts zu tun, sehen aber aus wie echte Pollenreihen. Die Abhängigkeit von Tag zu Tag bleibt bei Symptomen und Pollen erhalten. So entstehen **1999 Vergleiche** statt nur rund 150. Bei Usern mit mehreren Saisons wird jede Saison für sich getauscht. Reihen mit weniger als 80 % gemessenen Tagen werden nicht verwendet (betrifft Sion 2024).

`p_wert = (1 + Anzahl Vergleiche mit Effekt ≥ echtem Effekt) / (1 + 1999)`

Alle Vergleiche werden auf einmal als Matrix gerechnet (eine QR-Zerlegung pro Vergleich, danach nur noch kleine 7×7-Probleme). Laufzeit: ca. 0,14 s pro User, also rund 14 s für 100 User.

## 4. Korrektur für 7 Tests

Wer 7 Arten testet, findet öfter zufällig etwas: Mit 7 Tests à 5 % hätte etwa jeder dritte Nicht-Allergiker mindestens einen Fehlalarm. Wir korrigieren deshalb mit der **Holm-Methode** (`p_korr`). Sie hält die Wahrscheinlichkeit, bei einem User **irgendeinen** Fehlalarm zu haben, bei höchstens 5 %, ist aber weniger streng als die einfache Bonferroni-Korrektur.

> `erkannt = p_korr < 0.05 und effekt > 0`

## 5. Arten, die sich nicht trennen lassen

Blühen zwei Arten in der Saison des Users fast gleich (Korrelation der Merkmale > 0,8), kann keine Methode sicher sagen, welche der beiden die Symptome auslöst. Beide bekommen dann in `gruppe` denselben Eintrag, z. B. `"hasel/erle"`. Das heisst: „passt zu einer dieser Arten, welche ist unklar“. Hängt eine dritte Art an einer der beiden, kommt sie in dieselbe Gruppe (z. B. `"esche/birke/buche/eiche"`). Wie die Gruppen in der Auswertung zählen, ist mit Denis abgesprochen.

In den Tests mit echten Pollen war Birke fast immer in einer Gruppe, meist mit Esche.

## 6. Kontrollen

Getestet mit eigenen Testdaten und mit dem Platzhalter-Simulator von Denis, **nicht** mit Florians Simulator (die Simulation soll dem Schätzer unbekannt bleiben). Die endgültigen Zahlen stehen im Abschnitt „Ergebnisse“.

| Kontrolle | Ergebnis |
|---|---|
| Nicht-Allergiker (600 User, alle Stationen, auch stark zusammenhängende Symptome): mindestens 1 Art erkannt | **3,5 %** (Ziel: höchstens ca. 5 %) |
| Nicht-Allergiker: Anteil p-Werte < 0,05 pro Art | 3,7–6,0 % (Ziel: ca. 5 %) |
| Birkenallergiker, eigene Testdaten (100 User): Birke erkannt | 74 % |
| Platzhalter, 1 Saison (1000 User): echte Allergien erkannt | 48 % (Blockverschiebung: 34 %) |
| Platzhalter, 2 / 3 Saisons: echte Allergien erkannt | 73 % / 85 % |
| Platzhalter, Nachbarstation statt eigener Station | 36 % |
| Erkannte Arten, die weder Allergie noch in deren Gruppe sind (1 Saison) | 27 von 413 |
| 7 Zeilen pro User, Spalten wie in der Schnittstelle | erfüllt |

## 7. Beispiel

![Beispiel-User](abb_schaetzer_beispiel.png)

*Abbildung: Beispiel-User mit Birkenallergie (eigene Testdaten, Bern 2025, 163 Tage mit Eintrag). Links der Effekt pro Art, nur Birke wird erkannt. Rechts die Nullverteilung für Birke aus 1999 Vergleichen (y-Achse logarithmisch): Meist ist der Effekt 0, nur wenige Vergleiche erreichen den echten Effekt (rote Linie). p = 0,006, nach Holm-Korrektur 0,042.*

Die meisten Vergleiche liegen bei 0, weil fremde Pollen meist nicht zu den Symptomen passen und negative Koeffizienten nicht erlaubt sind. Die wenigen hohen Werte entstehen, wenn eine fremde Birkenreihe zufällig fast zur selben Zeit blüht wie die eigene.

## 8. Grenzen

- **Wenige Tage:** Unter 20 Tagen mit Eintrag gibt der Schätzer keinen Effekt aus. Mit einer Saison wird rund die Hälfte der Allergien gefunden, mit zwei bis drei Saisons deutlich mehr.
- **Verzögerung:** Das Merkmal mittelt nur heute und gestern. Reagiert ein User später (Platzhalter-Variante „unpassend“: 2 Tage verzögert, dazu Gewöhnung und Tagesform), findet der Schätzer kaum etwas (3 %).
- **Nicht trennbare Arten:** Für Arten in derselben Gruppe sagt das Ergebnis nur „eine davon“.
- Das Ergebnis ist ein Hinweis, keine Diagnose.
