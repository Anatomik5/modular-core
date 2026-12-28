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
| `unittest` | 44 Tests prüfen die Komponenten ohne laufendes Sprachmodell. |

Die eingebauten Regeln unterstützen kurze Anfragen auf Englisch und Russisch. Deshalb verwendet das Beispiel eine englische Frage.

## Was heute funktioniert

- **Austauschbare Module.** Über die [Modulschnittstelle](modules.md) binden Sie eigene Funktionen ein. Beispiele zeigen Berechnungen, Kalenderdaten, einen lokalen Lagerbestand und zwei Sensoren.
- **Nachvollziehbare Eingaben.** Der Datenbus meldet Fehler und Konflikte. Sie sehen, welche Daten das Antwortmodell erhält, und können SQLite als dauerhaften Speicher einbinden.
- **Lokale Ausführung.** Der Windows-Adapter hält pro Python-Interpreter einen Server aktiv. [GGUF-Modell starten](architecture.md).

## Bisherige Ergebnisse

Bei 32 kurzen Aufgaben im Prototyp V40 lieferte Qwen3.5 4B **allein 19 und mit Modulen 26 vollständig richtige Antworten**. Qwen3 8B erreichte allein 19. Alle sieben zusätzlichen Treffer entfielen auf Rechenaufgaben. Bei den zwölf allgemeinen Fragen blieben die Modelleingaben unverändert.

Diese Messung stammt aus dem Vorgängerprojekt. Die Qualität im freien Dialog und die Vergleichbarkeit mit Modellen mit 70 bis 200 Milliarden Parametern sind für das aktuelle Paket noch offen. [Diagramm und Versuchsaufbau](benchmarks.md).

## Nächste Schritte

Zuerst vergleichen wir vier Konfigurationen mit neuen Aufgaben und messen die gesamte Antwortzeit sowie den Speicherbedarf. Danach prüfen wir die Vorauswahl der Module und den Erhalt gespeicherter Daten beim Modellwechsel. [Fahrplan und Prüfkriterien](roadmap.md).
