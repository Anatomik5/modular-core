[Русский](../../benchmarks/README.md) · [English](../en/benchmarks.md) · **Deutsch** · [简体中文](../zh-CN/benchmarks.md)

[Übersicht](README.md)  ·  [Fahrplan](roadmap.md)  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  **Messwerte**  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../benchmarks/README.md).

# Versuch 05 · Kann 8B mit Fachmodellen 14B übertreffen?

[Protokoll](../../benchmarks/study05/protocol.md) · [Zulassung](../../benchmarks/study05/qualification/summary.json) · [Profil](../../benchmarks/study05/profile.json) · [Fragen](../../benchmarks/study05/final/questions.json) · [Referenzen](../../benchmarks/study05/final/rubrics.json) · [Bewertungen](../../benchmarks/study05/final/reviews.json) · [Übersicht](../../benchmarks/study05/final/summary.json)

![Ein Modell pro Frage · 32 neue Aufgaben](qualified.svg)

| Variante | Richtig | Code /8 | Mathe /8 | Allgemein /8 | Logik /8 | Spitze, MiB |
|---|---:|---:|---:|---:|---:|---:|
| 8B allein | 18/32 | 6 | 5 | 5 | 2 | 4656,1 |
| 8B mit Zulassung | 18/32 | 6 | 5 | 5 | 2 | 4656,1 |
| Ohne Zulassungstest | 14/32 | 4 | 3 | 5 | 2 | 4656,1 |
| 14B allein | 19/32 | 5 | 4 | 7 | 3 | 5624,8 |

Bei 32 neuen Fragen erreichte **8B mit Zulassungstest 18/32 und 14B allein 19/32**. Kein Fachmodell wurde zugelassen. Alle Antworten stammten daher von 8B. Ohne Zulassungstest waren es 14/32. Die Bibliothek enthält nominell 8B + 7B + 7B. Pro Anfrage antwortete ein Modell.

**Zulassung.** Auf getrennten Aufgaben erzielte Qwen2.5 Coder 7B 4/8 gegenüber 2/8 bei Qwen3 8B. Erforderlich waren mindestens fünf richtige Antworten, zwei Punkte Vorsprung und höchstens ein Verlust. Qwen2.5 Math 7B erreichte 0/8 gegenüber 3/8. Beide Aufgabensätze und die Schwellenwerte standen vorab fest. Das Profil mit Prüfsummen der Gewichte wurde vor dem Abschlusstest fixiert. Kein Training.

**Analyse.** Ohne Zulassungstest beantworteten Fachmodelle 12 Fragen. Bei f05 verbesserten sie die Antwort, bei f01, f02, f06, f09 und f11 verschlechterten sie diese. Erkannt wurden alle acht Codeaufgaben und drei von acht Mathematikaufgaben. Die Logikfrage f29 ging irrtümlich an Math. Auf allen Fachfragen im Abschlusstest erreichte Coder 4/8 gegenüber 6/8 bei 8B und Math 0/8 gegenüber 5/8. Math erreichte in allen 17 Aufrufen beider Serien die Grenze von 96 Tokens. Die Ergebnisse gelten für kurze Antworten. Längere Rechenwege bleiben ungeprüft.

**Vergleich.** Gegen Qwen3 14B gab es 5 Siege, 6 Niederlagen und 21 Gleichstände (zweiseitiger exakter Vorzeichentest p = 1). Weder Überlegenheit noch Gleichwertigkeit sind belegt. 14B war mit UD-IQ3_XXS stärker komprimiert als die anderen Modelle mit Q4_K_M. Der Spitzenbedarf einschließlich Gewichten lag 17 % niedriger. Die Mediane schließen Laden und Modellwechsel aus. Identische Eingaben je Modell wurden wiederverwendet. Beide verdeckten Bewertungen stimmten bei 32/32 und 81/81 Texten überein. Jede Gruppe des Abschlusstests enthält vier russische und vier englische Fragen. Die Auswertung benötigt `psutil`.

```sh
python -m benchmarks.selection_report qualification report benchmarks/study05/qualification
python -m benchmarks.selection_report final report benchmarks/study05/final
```

---

### Was die Protokolle belegen

Die Auswertung umfasst 81 gespeicherte Antworten auf 32 Fragen einschließlich fünf zusätzlicher Diagnoseaufrufe. Identische Anfragen an dasselbe Modell nutzten dieselbe Antwort. Die rückblickende Auswahl der besten bewerteten Antwort von 8B, Coder oder Math ergibt 19/32. Im Betrieb kennt der Router die Bewertungen nicht.

Die Variante ohne Zulassungstest würde in der protokollierten Reihenfolge 16 Modellwechsel benötigen. Die Gesamtzeit dieser Sitzung wurde nicht gemessen. Gespeichert sind RSS-Spitzenwerte und Stichprobenzahlen, die Zeitreihen fehlen. Die Grenze von 96 Tokens für Math, verschiedene Quantisierungen, 32 interne Fragen und manuelle Bewertungen begrenzen die Aussagekraft. Bei f32 kann man in Minute vier auch die Sieben-Minuten-Sanduhr umdrehen. Die Referenz nennt nur die Vier-Minuten-Sanduhr. Die ursprünglichen Bewertungen bleiben erhalten.

Ersetzen Sie `f05` durch eine beliebige Kennung bis `f32`. Diese Befehle benötigen nur die Standardbibliothek und starten kein Modell.

```sh
python -m benchmarks.inspect05
python -m benchmarks.inspect05 f05
```

# Versuch 04 · Helfen kleine Beratungsmodelle?

[Protokoll](../../benchmarks/study04/protocol.md) · [Fragen](../../benchmarks/study04/questions.json) · [Referenzen](../../benchmarks/study04/rubrics.json) · [Bewertungen](../../benchmarks/study04/reviews.json) · [Übersicht](../../benchmarks/study04/summary.json) · [Modellwechsel](../../benchmarks/study04/interactive.json)

![Ergebnisse für 48 neue Fragen](neural.svg)

| Variante | Richtig | RU /24 | EN /24 | Median, s | Spitze, MiB |
|---|---:|---:|---:|---:|---:|
| 4B allein | 23/48 | 10 | 13 | 8,105 | 2749,2 |
| 4B mit Werkzeugen | 23/48 | 10 | 13 | 8,107 | 2749,2 |
| 4B mit Hinweisen | 19/48 | 9 | 10 | 11,261 | 2749,2 |
| 8B allein | 25/48 | 14 | 11 | 18,386 | 4660,5 |

**Das Hauptziel wurde verfehlt.** Gegen Qwen3 8B allein erzielte Qwen3.5 4B mit Hinweisen 6 Siege, 12 Niederlagen und 30 Gleichstände (zweiseitiger exakter Vorzeichentest p = 0,238). Der Spitzenbedarf sank um 41 %, die Qualität stieg nicht. Je acht neue Fragen betrafen Logik, Code, Wissen, Sprache, Planung und Mathematik. Jede Gruppe enthielt vier russische und vier englische Fragen. Die bisherigen Werkzeuge lieferten keine Einträge. Daher waren die Eingaben beider 4B-Kontrollen identisch.

**Beitrag.** Von Qwen2.5 Instruct 1,5B kamen 20 von 28 Hinweisen an. Kein Gewinn, vier Verluste (n06, n23, n26, n42). Qwen2.5 Coder Instruct 1,5B lieferte sechs von acht Hinweisen. Bei n13 wurde der Zeichenindex korrigiert, bei n15 eine falsche Wörterbuchgröße übernommen. Insgesamt ein Sieg, fünf Niederlagen und 42 Gleichstände gegenüber der bisherigen 4B (p = 0,219). Gleiche Bewertungen können unterschiedliche Texte betreffen. Falsche Hinweise bestanden die Formatprüfung. Das Verfahren bleibt experimentell.

**Bewertung.** 158 Aufrufe ohne Kaltstarts. Identische Eingaben je Frage und Modell wurden wiederverwendet. Die verdeckten Bewertungen stimmten bei 120 von 122 Texten überein. Vor der Zuordnung wurden n25b und n39b für den richtigen Satz und die vollständige Reihenfolge im Fließtext anerkannt. Eine Ablehnung beider würde jede Variante einen Punkt kosten. Die Wortwahl deutete bisweilen auf eine Beratung hin. Kein Training oder Anpassen an Ergebnisse.

**Aufwand.** Die Mediane im laufenden Stapelbetrieb enthalten Beratung und Prüfung. Für 48 Fragen benötigte die 4B mit Hinweisen 537 s gegenüber 403 s zuvor. Die drei 4B-Varianten teilen eine Spitzenmessung. Der Vergleich umfasst die nacheinander geladenen Beratungsmodelle und die Gewichte. Ein separater interaktiver Aufruf mit Modellwechsel dauerte 12,28 s, die Wiederholung mit gespeichertem Hinweis und geladener 4B 6,13 s. Für die Auswertung wird `psutil` benötigt.

```sh
python -m benchmarks.neural_report report benchmarks/study04
```

---

# Versuch 03 · Kann 4B mit Modulen eine einzelne 8B übertreffen?

[Protokoll](../../benchmarks/study03/protocol.md) · [Fragen](../../benchmarks/study03/questions.json) · [Referenzen](../../benchmarks/study03/rubrics.json) · [Kontrolle](../../benchmarks/study03/control.jsonl) · [Neue Variante](../../benchmarks/study03/guided.jsonl) · [Bewertung](../../benchmarks/study03/reviews.json) · [Übersicht](../../benchmarks/study03/summary.json)

![Einfluss der Module](guided.svg)

| Variante | Richtig /32 | Fachfragen /18 | Übrige /14 | RU /16 | EN /16 | Median, s |
|---|---:|---:|---:|---:|---:|---:|
| 4B allein | 19 | 13 | 6 | 11 | 8 | 8,19 |
| 4B bisher | 23 | 13 | 10 | 13 | 10 | 8,19 |
| 4B vor Prüfung | 24 | 14 | 10 | 13 | 11 | 8,82 |
| 4B nach Prüfung | 25 | 15 | 10 | 13 | 12 | 8,82 |
| 8B allein | 18 | 11 | 7 | 10 | 8 | 17,64 |
| 8B bisher | 20 | 11 | 9 | 11 | 9 | 17,65 |
| 8B vor Prüfung | 25 | 16 | 9 | 13 | 12 | 17,69 |
| 8B nach Prüfung | 25 | 16 | 9 | 13 | 12 | 17,69 |

**Hauptvergleich.** 4B mit Modulen gewann gegen 8B allein in 9 Fällen, verlor in 2 und erreichte 21 Gleichstände. Der zweiseitige exakte Vorzeichentest ergab p = 0,0654 bei einem Schwellenwert von 0,05. Der Vorsprung gilt für diese Stichprobe. 18 von 32 Fragen betreffen gezielt Berechnungen. Die übrigen 14 umfassen sechs schwierige Bedingungen, vier bisherige Fähigkeiten und vier allgemeine Fragen. Bei den allgemeinen Fragen erreichten alle Varianten 2/4.

**Beiträge.** Die bisherige Variante brachte Qwen3.5 4B vier und Qwen3 8B zwei zusätzliche richtige Antworten. Aufgabenauswahl und Argumenterkennung brachten zusammen eine bzw. fünf weitere. Die Abdeckung stieg von 0 auf 12 von 18 Fachfragen. Alle zwölf Rechnungen stimmten. Bei den übrigen 14 Fragen blieben die drei Fachmodule inaktiv. Die Prüfung korrigierte bei 4B in h14 einmal 245 auf 265 Minuten. Bei 8B blieb alles unverändert. Bei h16 bestätigte die Prüfung die richtige Zahl 389 für 4B. Die falsche Begründung führte dennoch zu null Punkten.

**Methode.** Daten und Kriterien wurden vor dem Kontrolllauf festgelegt, die Erweiterung vor ihrem ersten Einsatz. Kein Training und keine Anpassung an Ergebnisse. Beide verdeckten Bewertungen stimmten bei 96/96 Texten überein. Gleiche Eingaben pro Frage und Modell wurden wiederverwendet. 96 Aufrufe ergaben einschließlich Zwischenstufen 256 Bewertungen. Die Mediane enthalten Vorbereitung, Generierung und gegebenenfalls Prüfung. Einige Messwerte werden gemeinsam genutzt. Der maximale Arbeitssatz mit Gewichten betrug 2750,0 bzw. 4658,7 MiB. Die Modelle liefen nacheinander auf der CPU bei höchstens 50 %, ohne GPU. Die Auswertung benötigt `psutil`.

```sh
python -m benchmarks.guidance_report report benchmarks/study03
```

---

# Versuch 02 · Zusätzliche Fachmodule

[Protokoll](../../benchmarks/study02/protocol.md) · [Aufgaben](../../benchmarks/study02/questions.json) · [Kriterien](../../benchmarks/study02/rubrics.json) · [Antworten](../../benchmarks/study02/generations.jsonl) · [Vergleiche](../../benchmarks/study02/summary.json) · [Kontrolltest](../../benchmarks/study02/direct/protocol.md) · [Kontrollergebnisse](../../benchmarks/study02/direct/summary.json)

![Versuch 02 · Zusätzliche Fachmodule](scale.svg)

| Variante | Richtig /30 | Fachfragen /12 | RU /15 | EN /15 | Median, s | p95, s |
|---|---:|---:|---:|---:|---:|---:|
| 4B allein | 14 | 7 | 5 | 9 | 6,94 | 10,28 |
| 4B bisher | 15 | 7 | 5 | 10 | 6,95 | 11,51 |
| 4B erweitert | 15 | 7 | 5 | 10 | 7,12 | 11,51 |
| 8B allein | 18 | 8 | 8 | 10 | 17,51 | 29,31 |
| 8B bisher | 20 | 8 | 9 | 11 | 17,52 | 29,31 |
| 8B erweitert | 20 | 8 | 9 | 11 | 17,73 | 29,31 |

**Hauptversuch.** 30 neue Fragen, je 15 auf Englisch und Russisch. Vier je Fachgebiet und je sechs zu schwierigeren Bedingungen, bisherigen Fähigkeiten und allgemeinen Aufgaben. Qwen3.5 4B und Qwen3 8B erhielten dieselben Rohdaten. Die bisherigen Module verbesserten eine Antwort bei 4B und zwei bei 8B, jeweils durch Signalverarbeitung.

Die neuen Module änderten die Eingabe nur bei zwei Umrechnungen. Beide Modelle lösten diese bereits richtig. Je Modell gab es gegenüber der bisherigen Variante null Siege, null Niederlagen und 30 Gleichstände. Das Verbesserungsziel wurde verfehlt. Bei den sechs schwierigen Aufgaben erzielten die erweiterten Modelle 1 und 3 Treffer, bei den sechs allgemeinen Fragen 6 und 4.

### Separater Versuch mit unterstützten Formulierungen

| Modell | Allein | Bisher | + Einheiten | + Prozent | + Zeit |
|---|---:|---:|---:|---:|---:|
| 4B | 9/12 | 9/12 | 9/12 | 10/12 | 10/12 |
| 8B | 8/12 | 8/12 | 9/12 | 10/12 | 12/12 |

Nach der geringen Erkennungsrate wurden separat zwölf neue Aufgaben mit unterstützten Vorlagen festgelegt. Code und Gewichte blieben unverändert. Jede Spalte ergänzt das vorige Profil um ein Modul. Alle zwölf Modulwerte waren korrekt. Bei 4B verbesserte sich eine Prozentaufgabe. 8B verbesserte eine Umrechnung, eine Prozentaufgabe und zwei Zeitspannen. Keine Bewertung sank. Bei d11 verwarf 4B die richtigen 273 Minuten. Bei d12 vertauschte es in der Erklärung Anfang und Ende. Beide Reihen prüfen unterschiedliche Bedingungen und bleiben getrennt.

### Messung

Fünf Profile je Modell ergaben 300 bzw. 120 Kombinationen. Identische Eingaben bei gleicher Aufgabe und gleichem Modell teilten sich eine Antwort. Ohne Startanfragen waren es 68 bzw. 48 Generierungen. Die beiden verblindeten Bewertungen stimmten bei 67/68 bzw. 48/48 Antworten überein. Die Abweichung wurde vor der Zuordnung geklärt. Kein Training und keine Anpassung anhand der Ergebnisse.

Die Zeiten kombinieren die gemessene Vorbereitung mit der jeweiligen Generierung einschließlich lokaler Übertragung. Die höchsten Arbeitssätze im Hauptversuch betrugen über alle Profile je Modell 2749,8 und 4657,4 MiB. Die erste Anfrage samt Start dauerte 5,41–5,48 bzw. 10,19–13,22 s. CPU-Limit 50 %, GPU deaktiviert. Für die Neuberechnung ist `psutil` erforderlich.

```sh
python -m benchmarks.scale_report report benchmarks/study02
python -m benchmarks.direct report benchmarks/study02/direct
```

---

# Versuch 01 · Vier Konfigurationen

[Protokoll](../../benchmarks/protocol.md) · [Aufgaben](../../benchmarks/questions.json) · [Kriterien](../../benchmarks/rubrics.json) · [Antworten](../../benchmarks/study01/answers.jsonl) · [Alle Vergleiche](../../benchmarks/study01/summary.json)

![Versuch 01 · Vier Konfigurationen](trial01.svg)

| Betrieb | Richtig /24 | Rechnen | Grenzfälle | Allgemein | Sensoren | Median | p95 | Start |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 4B | 3 | 0 | 1 | 2 | 0 | 7,95 | 14,31 | 5,61 |
| 4B + | 10 | 5 | 0 | 2 | 3 | 9,61 | 14,91 | 5,49 |
| 8B | 9 | 2 | 4 | 2 | 1 | 20,94 | 37,78 | 9,96 |
| 8B + | 17 | 6 | 3 | 2 | 6 | 24,18 | 39,84 | 13,06 |

Das Pluszeichen kennzeichnet die Module. Jede Gruppe enthält sechs Aufgaben. Alle Zeiten sind in Sekunden angegeben. Median und p95 umfassen Kontextaufbau, Signalverarbeitung, lokale Übertragung und Textgenerierung bei 24 Anfragen mit laufendem Server. Für den Kaltstart wurde eine separate Anfrage einschließlich Serverstart gemessen, ohne den Dateicache des Betriebssystems zu leeren.

## Ergebnisse

- **4B mit Modulen gegen 8B allein.** Sieben Siege, sechs Niederlagen und elf Gleichstände. Exakter zweiseitiger Vorzeichentest p = 1,00. Die Kriterien für eine größere Wiederholung sind erfüllt. Überlegenheit oder Gleichwertigkeit sind damit nicht belegt.
- **Beim selben Modell.** Bei 4B verbesserten sich acht Antworten und eine verschlechterte sich. Bei 8B waren es neun und eine. Beide zählten zunächst sechs Tage vom 28. April bis einschließlich 3. Mai. Danach übernahmen beide den Kalenderwert von fünf Tagen, der den Starttag ausschloss.
- **Zwei Signale.** Beide Varianten erhielten Pixel, Kraft und Helligkeitsformel. Die Module lieferten die mittlere Helligkeit und die der Kraft entsprechende Intensität. Bei q19 erhielt 4B die korrekten Werte 0,631 und 0,600 und wählte trotzdem den kleineren. Geprüft wird die Nutzung von Zahlen im Text. Rückschlüsse auf subjektives Erleben sind nicht möglich.
- **Allgemeine Fragen.** Bei allen sechs Anfragen blieb die Eingabe gleich. Beide Modelle wiederholten ihre jeweiligen Antworten wortgleich. Die kurzen Anfragen hatten keinen Gesprächsverlauf.

## Bedingungen und Grenzen

Die höchste gemessene Summe der Arbeitssätze betrug bei Qwen3.5 4B 2748,9 MiB und bei Qwen3 8B 4656,8 MiB. Windows meldete für den Server allein Spitzen von 2691,7 und 4599,4 MiB. Die Messungen mit 50 ms Pause zwischen den Abfragen enthalten Gewichte, Startprozess und Anwendung. Gemeinsame Seiten können doppelt zählen und kurze Spitzen fehlen. Die Betriebsarten wechselten sich auf demselben Server ab. Die Speicherwerte gelten daher je Modell.

24 neue englische und russische Aufgaben, 96 getrennte Generierungen, höchstens 96 Token, bis zu 50 % CPU, ohne GPU und ohne neuronales Planungsmodell. Drei Antworten erreichten die Längengrenze. Ein Punkt erforderte ein korrektes Ergebnis, alle verlangten Teile und eine sachlich richtige Begründung. Zwei unabhängige verblindete Auswertungen stimmten bei 70 von 74 verschiedenen Antworten überein. Vier Abweichungen wurden vor der Zuordnung geklärt. Die beiden ursprünglichen Bewertungen ergaben für 4B+ gegen 8B jeweils 12 zu 10 und 10 zu 10. Diese interne Prüfung wurde nicht extern validiert. Die veröffentlichten Fragen dienen künftig als Regressionstests.

Für die Neuberechnung im Stammverzeichnis benötigen Sie `psutil` (getestet mit 7.1.0). Modellgewichte sind nicht erforderlich. [Bewertungen und Entscheidungen](../../benchmarks/study01/reviews.json).

```sh
python -m benchmarks.evaluate report benchmarks/study01
```

## Prototyp V40 · Archiv

![Vollständig richtige Antworten und Arbeitssatz](comparison.svg)

| Modell | Betrieb | Richtig /32 | Rechnen /20 | Allgemein /12 | Mittel, s | RAM, MiB |
|---|---|---:|---:|---:|---:|---:|
| Qwen3.5 4B | Allein | 19 | 9 | 10 | 8,79 | 2725 |
| Qwen3.5 4B | V39 | 23 | 13 | 10 | 9,46 | 2725 |
| Qwen3.5 4B | V40 | 26 | 16 | 10 | 9,65 | 2725 |
| Qwen3 8B | Allein | 19 | 10 | 9 | 20,51 | 4619 |
| Qwen3 8B | V39 | 24 | 15 | 9 | 22,21 | 4619 |
| Qwen3 8B | V40 | 24 | 15 | 9 | 21,43 | 4619 |

### Versuchsaufbau

Für jedes Modell gab es drei Betriebsarten. Das einzelne Modell erhielt die Frage. V39 ergänzte das Ergebnis eines Fachmoduls. V40 prüfte zusätzlich die Wahl der Operation. Acht Gruppen mit je vier Aufgaben deckten Arithmetik und Python, Textaufgaben, Listen, zusammengesetzte Operationen, Grenzfälle, Logik, Lesen und Alltagserklärungen ab.

Die 32 Anfragen bildeten 16 englisch-russische Paare. Die Bewertung erfolgte durch eine einzige Prüfinstanz mit verdeckten Konfigurationsnamen. Bei identischen Eingaben für dasselbe Modell wurde die Antwort wiederverwendet. Die Testfragen wurden nicht zum Training verwendet. Die Antwortlänge war auf 96 Token begrenzt.

Beim Wechsel von V39 zu V40 verbesserte sich 4B bei fünf Antworten und verschlechterte sich bei zwei. Bei 8B gab es zwei Verbesserungen und zwei Verschlechterungen. In beiden Fällen verwarf der Filter gelegentlich hilfreiche Angaben zu Wiederholungen. Gegen 8B allein erzielte 4B + V40 acht Siege, eine Niederlage und 23 Gleichstände. Der zweiseitige Test für gepaarte Daten ergab p = 0,0625. Die Stichprobe war klein und enthielt viele Rechenaufgaben.

### Grenzen der Messung

Die CPU-Nutzung war auf 50 % begrenzt, die GPU deaktiviert. Die mittlere Generierungszeit enthält die Textgenerierung des Planungsmodells, sofern es aufgerufen wurde. Laden, Entladen, Weiterleitung und Prüfung sind ausgenommen. Der erste Start dauerte bei 4B 6,31 s und bei 8B 7,34 s.

Angegeben ist der größte nach der Generierung gemessene Arbeitssatz. Kurze Spitzen können fehlen. Bei gleichem Antwortmodell änderten die Module den Speicherbedarf kaum. Speicher lässt sich sparen, wenn für die Aufgabe ein kleineres Modell genügt.
