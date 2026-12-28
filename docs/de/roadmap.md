[Русский](../../ROADMAP.md) · [English](../en/roadmap.md) · **Deutsch** · [简体中文](../zh-CN/roadmap.md)

[Übersicht](README.md)  ·  **Fahrplan**  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  [Messwerte](benchmarks.md)  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../ROADMAP.md).

# Fahrplan

Für welche Aufgaben kann ein kleines lokales Modell mit Spezialmodulen ein größeres Modell auf demselben Rechner ersetzen? Entscheidend sind **Qualität der fertigen Antwort**, gesamte Antwortzeit und maximaler Speicherbedarf.

## Umgesetzt und geprüft

| Komponente | Was sich heute prüfen lässt |
|---|---|
| Kern und Datenbus | Funktionen ohne Änderung am Kern einbinden oder entfernen. Herkunft, Konflikte und Paketgröße prüfen. |
| Speicher | Lese- und Schreibrechte je Bereich, Zwischenspeicher, RAM oder SQLite. Vektoren erreichen nur Empfänger mit passendem Vektorraum. |
| Orchestrierung | Regeln wählen die Rechenart. Ein optionales Planungsmodell kann eine Operation vorschlagen, die das Programm mit der Frage abgleicht. Das Antwortmodell lässt sich über einen Alias wechseln. |
| Ressourcen | Ein aktiver Server pro Interpreter. Die lokale GGUF-Ausführung auf der CPU wurde unter Windows mit Ressourcenlimits geprüft. |
| Erweiterungen | Helligkeitsmessung und Simulation eines Fingers laufen zusammen. Wird eine Quelle entfernt, funktioniert die andere weiter. |

[Änderung Nr. 1](https://github.com/Anatomik5/modular-core/issues/1) korrigierte Summen mit ausdrücklich erwünschten Wiederholungen. Bei 135 Logikprüfungen stieg die Zahl der richtigen Entscheidungen einschließlich begründeter Ablehnungen von 75 auf 135. [Änderung Nr. 2](https://github.com/Anatomik5/modular-core/issues/2) verhindert, dass ein inaktives Rechenmodul andere Daten verdrängt. Bei 21 Konfigurationspaaren sank die Zahl der Abweichungen von 11 auf 0. Diese Zahlen betreffen die beiden Korrekturen.

## Geplante Arbeiten nach Priorität

| Etappe | Aufgabe | Abnahmekriterium |
|---|---|---|
| 01 · Ausgangsmessung | 4B und 8B jeweils mit und ohne Module an neuen Fragen vergleichen. Freie Antworten, Fragen ohne passendes Werkzeug und Aufgaben mit zwei Quellen aufnehmen. | Für alle vier Varianten liegen paarweise Gewinne und Verluste, Median und 95. Perzentil der gesamten Antwortzeit, Kaltstart und maximaler RAM-Bedarf einschließlich Gewichten vor. |
| 02 · Vorauswahl | Fähigkeiten und Kosten je Modul beschreiben. Die Vorauswahl mit dem Aufruf aller registrierten Funktionen vergleichen. | Weniger unnötige Aufrufe. Auf zurückgehaltenen Daten werden keine zusätzlichen benötigten Quellen übersehen und der Anteil vollständig richtiger Antworten bleibt mindestens gleich. |
| 03 · Einfluss der Daten | Bei unveränderter Frage jeweils eine Beobachtung ändern. Richtige, fehlende und widersprüchliche Einträge vergleichen. | Sachgerechte Änderungen, Fehler durch falsche Einträge und Rückschritte bei allgemeinen Fragen sind getrennt ausgewiesen. |
| 04 · Übertragbarer Speicher | Quelle, Ablaufdatum und Version speichern. Modell wechseln, Anwendung neu starten und einzelne Rechte entziehen. | Das neue Modell erhält aktuelle, freigegebene Fakten. Abgelaufene, gesperrte und fremde Einträge gelangen nicht in den Kontext. |
| 05 · Konfigurierbare Systeme | Eine unabhängige Laufzeitumgebung und ein neues Fachmodul über eine Konfigurationsdatei einbinden. | Zwei verschiedene Systeme laufen ohne Kernänderungen oder Nachtraining. Der Ausfall einer Quelle beeinträchtigt die übrigen Komponenten nicht. |

## Entscheidungskriterium

Vor jedem Versuch werden der zulässige Qualitätsverlust und der Ressourcenrahmen festgelegt. Verfehlt das kleinere System eine dieser Vorgaben, bleibt für diese Aufgabe die einfachere Variante im Einsatz. Training, Kalibrierung und Endprüfung nutzen getrennte Daten. Die [Ergebnisse des Prototyps](benchmarks.md) dienen als historischer Bezugspunkt.
