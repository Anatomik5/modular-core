[Русский](../../benchmarks/README.md) · [English](../en/benchmarks.md) · **Deutsch** · [简体中文](../zh-CN/benchmarks.md)

[Übersicht](README.md)  ·  [Fahrplan](roadmap.md)  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  **Messwerte**  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../benchmarks/README.md).

# Vergleich bei kurzen Anfragen

**Historische Messung aus V40.** Die eigenständige Bibliothek setzt den Kontext anders zusammen und verwendet andere Quellenkennungen. Eine neue verblindete Auswertung steht noch aus.

![Vollständig richtige Antworten und Arbeitssatz](comparison.svg)

| Modell | Betrieb | Richtig /32 | Rechnen /20 | Allgemein /12 | Mittel, s | RAM, MiB |
|---|---|---:|---:|---:|---:|---:|
| Qwen3.5 4B | Allein | 19 | 9 | 10 | 8,79 | 2725 |
| Qwen3.5 4B | V39 | 23 | 13 | 10 | 9,46 | 2725 |
| Qwen3.5 4B | V40 | 26 | 16 | 10 | 9,65 | 2725 |
| Qwen3 8B | Allein | 19 | 10 | 9 | 20,51 | 4619 |
| Qwen3 8B | V39 | 24 | 15 | 9 | 22,21 | 4619 |
| Qwen3 8B | V40 | 24 | 15 | 9 | 21,43 | 4619 |

## Versuchsaufbau

Für jedes Modell gab es drei Betriebsarten. Das einzelne Modell erhielt die Frage. V39 ergänzte das Ergebnis eines Fachmoduls. V40 prüfte zusätzlich die Wahl der Operation. Acht Gruppen mit je vier Aufgaben deckten Arithmetik und Python, Textaufgaben, Listen, zusammengesetzte Operationen, Grenzfälle, Logik, Lesen und Alltagserklärungen ab.

Die 32 Anfragen bildeten 16 englisch-russische Paare. Die Bewertung erfolgte durch eine einzige Prüfinstanz mit verdeckten Konfigurationsnamen. Bei identischen Eingaben für dasselbe Modell wurde die Antwort wiederverwendet. Die Testfragen wurden nicht zum Training verwendet. Die Antwortlänge war auf 96 Token begrenzt.

Beim Wechsel von V39 zu V40 verbesserte sich 4B bei fünf Antworten und verschlechterte sich bei zwei. Bei 8B gab es zwei Verbesserungen und zwei Verschlechterungen. In beiden Fällen verwarf der Filter gelegentlich hilfreiche Angaben zu Wiederholungen. Gegen 8B allein erzielte 4B + V40 acht Siege, eine Niederlage und 23 Gleichstände. Der zweiseitige Test für gepaarte Daten ergab p = 0,0625. Die Stichprobe war klein und enthielt viele Rechenaufgaben.

## Grenzen der Messung

Die CPU-Nutzung war auf 50 % begrenzt, die GPU deaktiviert. Die mittlere Generierungszeit enthält die Textgenerierung des Planungsmodells, sofern es aufgerufen wurde. Laden, Entladen, Weiterleitung und Prüfung sind ausgenommen. Der erste Start dauerte bei 4B 6,31 s und bei 8B 7,34 s.

Angegeben ist der größte nach der Generierung gemessene Arbeitssatz. Kurze Spitzen können fehlen. Bei gleichem Antwortmodell änderten die Module den Speicherbedarf kaum. Speicher lässt sich sparen, wenn für die Aufgabe ein kleineres Modell genügt. Der [nächste Vergleich](roadmap.md) soll den gesamten Ablauf erfassen.
