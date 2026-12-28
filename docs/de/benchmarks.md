[Русский](../../benchmarks/README.md) · [English](../en/benchmarks.md) · **Deutsch** · [简体中文](../zh-CN/benchmarks.md)

[Übersicht](README.md)  ·  [Fahrplan](roadmap.md)  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  **Messwerte**  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../benchmarks/README.md).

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
