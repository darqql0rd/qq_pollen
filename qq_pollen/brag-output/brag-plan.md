# QQ Pollen – Brag-Plan

**Was:** Handy-Web-App mit der Pollenlage pro Messstation in der Schweiz (15 Stationen, 7 Arten), einem Beschwerden-Tagebuch und einer Einschätzung, auf welche Pollen man reagiert.
**Für wen:** Leute mit Heuschnupfen, die nicht wissen, worauf sie eigentlich reagieren.
**Was es abhebt:** Es vergleicht das eigene Tagebuch mit den gemessenen Pollen und sagt „Deine Beschwerden passen zu Birke.“ Und es fliegt eine 8-Bit-Hummel herum.
**Stärkste Aussage:** „Deine Beschwerden passen zu Birke.“ (echter App-Text, Beispiel-Tagebuch Bern)
**Visueller Hook:** riesiges „Du niest.“, die Hummel der App fliegt mit Pollenspur durchs Bild.
**Echte UI:** die App selbst in iframes (ui/index.html mit ui/daten.js), Ansichten Heute, Detailblatt Birke, Tagebuch, Einschätzung samt Diagramm.
**Ton:** default – verspielt, sauber, ruhig. Freundliches Schweizer Deutsch (ss statt ß).
**Share-Zeile:** Du niest, aber worauf? QQ Pollen vergleicht dein Tagebuch mit den Pollenmessungen deiner Station.

**Daten:** nur die Beispieldaten der App (Messwerte MeteoSchweiz, erfundenes Beispiel-Tagebuch). Keine Personendaten. Die App-Hummel wird im Video selbst gezeichnet (gleicher Sprite-Code), damit sie nicht zufällig fliegt.

## Look
Papier #F2F4EF, Tinte #18261E, Moos #2F5D46, Stufenfarben #B9D27A #EDC03A #E3782B #B5372A, Schrift Schibsted Grotesk.
Handy rechts (390×844 CSS, ×1.12), Text links, gross. Übergang zwischen den App-Ansichten: Schiebe-Wechsel wie in einer echten App (neue Ansicht schiebt von rechts herein, alte weicht 120 px nach links), statt des ursprünglich geplanten Balken-Wischers.

## Musik
120 BPM (Schlag 0,5 s, Takt 2 s), F-Dur, F – Dm – B – C. Weiche Kick, Snap auf 2 und 4, leise Hats, Bass, Marimba-Plucks, Pad. Effekte in F-Dur: Hummel-Summen (nur Hook), Tipp-Töne als Marimba, weiche Whooshes auf die Schnitte, kleines Arpeggio auf „Gesundheit.“ Alles auf dem Raster ab Bild 0.

## Storyboard (20,0 s, 30 fps = 600 Bilder)

| # | Zeit | Bild | Text | Ton |
|---|---|---|---|---|
| 1 Hook | 0,0–3,0 | Papier. „Du niest.“ (0,1) dann „Aber worauf?“ (1,0). Die Hummel fliegt von rechts herein, Pollenspur. | Du niest. / Aber worauf? | Pad + Summen, Pluck-Motiv |
| 2 Reveal | 3,0–7,0 | Hook raus nach links, Handy fährt von unten hoch mit „Heute“ (Bern). Zeilen kommen gestaffelt. Links Wortmarke. | QQ Pollen / Die Pollenlage für deine Station. Jeden Morgen. | Kick setzt ein, Whoosh 3,0 |
| 3 Highlight 1 | 7,0–10,0 | Tipp auf „Birke“ (7,5) → Detailblatt fährt hoch: Stufe, Pollen/m³, 14-Tage-Balken. | Jede Pollenart einzeln. Mit Verlauf. | Tipp-Ton 7,5 |
| 4 Highlight 2 | 10,0–13,5 | Wechsel auf „Tagebuch“. Tipp auf „Deutlich“ (11,0), Kästchen heute färbt sich. | Einmal am Tag tippen, wie es dir geht. | Tipp-Ton 11,0 |
| 5 Highlight 3 | 13,5–17,0 | „Einschätzung“: „Deine Beschwerden passen zu Birke.“ Ab 15,0 scrollt es zum Diagramm, Pollen und Beschwerden zeichnen sich. | Dein Tagebuch gegen die Messdaten. | Whoosh 13,5 |
| 6 Outro | 17,0–20,0 | Handy raus, „Gesundheit.“ gross, darunter Wortmarke QQ Pollen, Hummel landet. Kleingedruckt: Ein Hinweis, keine Diagnose. FHNW-Projekt · Daten: MeteoSchweiz | Gesundheit. | Arpeggio, Schlussakkord |

Schnitte auf 3,0 / 7,0 / 10,0 / 13,5 / 17,0 – alle auf Schlägen.

## Umsetzung
Komposition `work/comp/index.html` (App in iframes, jedes Bild eine reine Funktion der Zeit), Aufnahme per Chrome headless über CDP (`work/capture.mjs`), Musik und Effekte per numpy (`work/audio.py`), Kodierung über Windows MediaComposition (`~/bin/frames_to_mp4.ps1 -audio`). Poster = Bild 255 (7,5 s, Detailblatt Birke), als Bild 0 eingebacken.
