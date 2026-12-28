[Русский](../../README.md) · [English](../en/README.md) · **Deutsch** · [简体中文](../zh-CN/README.md)

![Modular Core](cover.svg)

**Übersicht**  ·  [Fahrplan](roadmap.md)  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  [Messwerte](benchmarks.md)  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../README.md).

**Kann ein Laptop bei Ihren Aufgaben mit einem größeren Modell mithalten?** Mit Modular Core lässt sich das überprüfen. Ein kleines Sprachmodell formuliert die Antwort. Einzelne Module übernehmen Berechnungen, schlagen Daten nach und verarbeiten Messwerte. Bei Bedarf lädt die lokale Laufzeitumgebung mehrere Sprachmodelle nacheinander.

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

## Kann 8B mit Fachmodellen 14B übertreffen?

Bei 32 neuen Fragen erreichte **8B mit Zulassungstest 18/32 und 14B allein 19/32**. Kein Fachmodell wurde zugelassen. Alle Antworten stammten daher von 8B. Ohne Zulassungstest waren es 14/32. Die Bibliothek enthält nominell 8B + 7B + 7B. Pro Anfrage antwortete ein Modell.

![Ein Modell pro Frage · 32 neue Aufgaben](qualified.svg)

[Einzelergebnisse](benchmarks.md) · [QualifiedPipeline](modules.md)

## Modellauswahl prüfen

```sh
python -m modular_core.qualified "What does Python print(len([])) output?" --profile benchmarks/study05/profile.json
```

Die Entscheidung lässt sich ohne Gewichte prüfen. Zur Generierung `--models models.local.toml` ergänzen. [Einrichtung](modules.md) · [Fahrplan](roadmap.md)
