[Русский](../../README.md) · [English](../en/README.md) · **Deutsch** · [简体中文](../zh-CN/README.md)

![Modular Core](cover.svg)

**Übersicht**  ·  [Fahrplan](roadmap.md)  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  [Messwerte](benchmarks.md)  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../README.md).

**Kann ein Laptop mit einem größeren Sprachmodell mithalten, wenn Fachmodelle einzelne Aufgaben übernehmen?** Modular Core ist eine Python-Testumgebung für diese Frage. In einer Variante erhält das Antwortmodell Berechnungen und Messwerte von austauschbaren Funktionen. In einer anderen wählt der Router pro Anfrage ein lokales Modell aus. Die Laufzeitumgebung lädt die Modelle nacheinander, um den maximalen Speicherbedarf zu begrenzen.

> **Fazit zu 0.4.0 · Die Arbeit am Modellrouting ruht.** Qwen3 8B allein löste 18 von 32 Aufgaben im Abschlusstest. Mit Zulassungstest blieb es bei 18/32, ohne ihn sank das Ergebnis auf 14/32. Qwen3 14B löste 19/32. Die Fachmodelle brachten hier keinen Vorteil.

![Richtige Antworten von 32, Median der Antwortzeit und maximaler Speicherbedarf für vier Varianten](qualified.svg)

_Die Zeitmessung erfolgte nach dem Aufwärmen und schließt Laden und Modellwechsel aus. Die Gewichte von 14B waren stärker quantisiert. Alle Modelle liefen auf der CPU._

Beide Qwen2.5-Fachmodelle mit je 7B scheiterten am Zulassungstest. Somit schrieb 8B in dieser Konfiguration alle 32 Antworten. Der Spitzenwert des Arbeitsspeichers lag 17 % unter dem von 14B und entsprach dem von 8B allein. „22B“ ist die Summe der nominalen Modellgrößen auf der Festplatte. Pro Anfrage antwortete nur ein Modell.

**Wo halfen Module?** In Versuch 03 erhöhten Rechenwerkzeuge und Ergebnisprüfung die Trefferzahl von 4B von 19 auf 25 von 32. In Versuch 04 sank sie durch Hinweise zweier kleiner Sprachmodelle von 23 auf 19 von 48. Die Versuche verwendeten unterschiedliche Fragen. [Alle fünf Versuche und das V40-Archiv](benchmarks.md) · [Aufbau des Kerns](architecture.md)

## Ergebnisse ohne Modellgewichte prüfen

Laden Sie das Repository herunter oder führen Sie die folgenden Befehle mit Python 3.12+ aus. Der erste Python-Befehl berechnet die Ergebnisse aus den Protokollen. Der zweite zeigt eine Aufgabe, den Bewertungsmaßstab, alle Antworten und ihre Bewertungen.

```sh
git clone https://github.com/Anatomik5/modular-core.git
cd modular-core
python -m benchmarks.inspect05
python -m benchmarks.inspect05 f05
```

Bei der SQLite-Aufgabe **f05** lieferte das Programmiermodell korrekt `5, 2`. Beide größeren Modelle antworteten mit `8, 5`. Nur hier korrigierte ein Fachmodell einen Fehler von 8B. Selbst bei vorab bekannten Bewertungen ergäbe die beste Auswahl aus den gespeicherten Antworten von 8B und den beiden Fachmodellen **19/32**. Diese Grenze gilt nur für die vorliegenden Antworten und Bewertungen.

[Versuchsplan](../../benchmarks/study05/protocol.md) · [Antworten und Bewertungen](../../benchmarks/study05/final/) · [Auswertungscode](../../benchmarks/inspect05.py) · [Entscheidungskriterien](roadmap.md)

## Schnellstart

Führen Sie diese Befehle im Stammverzeichnis des Projekts aus. Python 3.12+ mit Standardbibliothek genügt. Dafür brauchen Sie weder Modelldateien noch eine Internetverbindung.

```sh
python -m modular_core "Sum the even values in [7, 12, 4, 5]."
python -m examples.sensors
python -m unittest discover -s tests
```

| Befehl | Erwartetes Ergebnis |
|---|---|
| `modular_core` | Im Ergebnis steht `16`. Rechenoperation und Begründung lassen sich vor dem Modellaufruf prüfen. |
| `examples.sensors` | Die mittlere Helligkeit der Probe beträgt `0.500`. Nach dem Entfernen des simulierten Fingers bleiben nur die Bilddaten übrig. |
| `unittest` | 82 Tests prüfen die Komponenten ohne laufendes Sprachmodell. |

Die eingebauten Regeln unterstützen kurze Anfragen auf Englisch und Russisch. Deshalb verwendet das Beispiel eine englische Frage.

## Was heute funktioniert

- **Austauschbare Module.** Über die [Modulschnittstelle](modules.md) binden Sie eigene Funktionen ein. Beispiele zeigen Berechnungen, Kalenderdaten, einen lokalen Lagerbestand und zwei Sensoren.
- **Nachvollziehbare Eingaben.** Der Datenbus meldet Fehler und Konflikte. Sie sehen, welche Daten das Antwortmodell erhält, und können SQLite als dauerhaften Speicher einbinden.
- **Lokale Ausführung.** Der Windows-Adapter hält pro Python-Interpreter einen Server aktiv. [GGUF-Modell starten](architecture.md).

## Modellauswahl prüfen

```sh
python -m modular_core.qualified "What does Python print(len([])) output?" --profile benchmarks/study05/profile.json
```

Die Entscheidung lässt sich ohne Gewichte prüfen. Zur Generierung `--models models.local.toml` ergänzen. [Einrichtung](modules.md) · [Fahrplan](roadmap.md)
