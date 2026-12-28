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
| `unittest` | 71 Tests prüfen die Komponenten ohne laufendes Sprachmodell. |

Die eingebauten Regeln unterstützen kurze Anfragen auf Englisch und Russisch. Deshalb verwendet das Beispiel eine englische Frage.

## Was heute funktioniert

- **Austauschbare Module.** Über die [Modulschnittstelle](modules.md) binden Sie eigene Funktionen ein. Beispiele zeigen Berechnungen, Kalenderdaten, einen lokalen Lagerbestand und zwei Sensoren.
- **Nachvollziehbare Eingaben.** Der Datenbus meldet Fehler und Konflikte. Sie sehen, welche Daten das Antwortmodell erhält, und können SQLite als dauerhaften Speicher einbinden.
- **Lokale Ausführung.** Der Windows-Adapter hält pro Python-Interpreter einen Server aktiv. [GGUF-Modell starten](architecture.md).

## Helfen kleine Beratungsmodelle?

Bei 48 neuen Fragen erzielte 4B mit Hinweisen **19/48**, die bisherige 4B **23/48** und 8B allein **25/48**. Die Hinweise korrigierten eine Antwort und verschlechterten fünf. `Ensemble` wird separat aktiviert. Die Standardanwendung bleibt unverändert.

![Ergebnisse für 48 neue Fragen](neural.svg)

[Einzelergebnisse](benchmarks.md) · [Ensemble](modules.md)

## Kann 4B mit Modulen eine einzelne 8B übertreffen?

Bei 32 neuen Fragen erreichte **4B mit Modulen 25 und 8B allein 18 Punkte**. Mit Modulen erzielten beide Modelle 25 Punkte. Die Differenz zwischen 4B mit Modulen und 8B allein verfehlte die vorab festgelegte Signifikanzschwelle im gepaarten Test. Bei den vier allgemeinen Fragen lagen alle Varianten zweimal richtig.

![Einfluss der Module](guided.svg)

[Ergebnisse und Grenzen](benchmarks.md) · [GuidedPipeline](modules.md)

## Was bringen zusätzliche Fachmodule?

Neu sind Einheitenumrechnung, Prozentrechnung und Zeitspannen. Bei 30 neuen Fragen **verbesserte sich keines der Modelle gegenüber der bisherigen Konfiguration**. Die Module erkannten zwei von zwölf fachlich passenden Aufgaben. Beide Modelle lösten diese bereits richtig.

![Beitrag zusätzlicher Fachmodule](scale.svg)

In einem separaten Test mit unterstützten Vorlagen waren alle zwölf Einträge korrekt. Bei 4B kam eine vollständig richtige Antwort hinzu, bei 8B waren es vier. [Einzelmodelle, Antwortzeiten und Speicher](benchmarks.md).

## Neue Module ausprobieren

```sh
python -m modular_core "Decrease 150 by 20%." --specialists
```

Unter `records` erscheint `120`. Ohne den Schalter bleibt die bisherige Konfiguration erhalten. [Beispiele](modules.md) · [Fahrplan](roadmap.md)
