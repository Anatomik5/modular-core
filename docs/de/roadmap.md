[Русский](../../ROADMAP.md) · [English](../en/roadmap.md) · **Deutsch** · [简体中文](../zh-CN/roadmap.md)

[Übersicht](README.md)  ·  **Fahrplan**  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  [Messwerte](benchmarks.md)  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../ROADMAP.md).

# Fahrplan

**Stand nach 0.4.0.** Die Arbeit am Routing zwischen Sprachmodellen ruht. Die folgenden Abschnitte dokumentieren bisherige Ergebnisse und frühere Hypothesen. Es gibt dafür keinen Zeitplan.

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

## Reichweite der Fachmodule

Mit `--specialists` stehen Einheiten, Prozentrechnung und Zeitspannen zur Verfügung. In [Versuch 02](benchmarks.md) änderten die neuen Module die Modelleingabe nur bei 2 von 12 passenden Fragen. Beide Modelle beantworteten diese ohnehin richtig. Bei 30 neuen Aufgaben blieb die Gesamtpunktzahl gegenüber der vorherigen Konfiguration unverändert.

**Versuch 03.** `GuidedPipeline` trennt Aufgabenauswahl, Argumenterkennung und Ergebnisprüfung. Bei denselben 18 neuen Fachfragen lieferte die vorherige Version 0 und die neue 12 Berechnungen. Bei den 14 Transfer- und Kontrollaufgaben blieben die drei Fachmodule inaktiv.

**Versuch 04.** Zwei kleine Modelle lieferten Hinweise. Unzuverlässige Vorschläge zu erkennen bleibt eine offene Aufgabe. An neuen Fragen sollen ein unabhängiger Entwurf mit anschließender Prüfung und die direkte Übergabe des Hinweises verglichen werden. Dabei zählen auch Verschlechterungen und die Kosten des zweiten Durchlaufs.

**Versuch 05.** Ein Modell pro Frage wird nach getrennter Eignungsprüfung ausgewählt.

## Wann lohnt sich ein neuer Versuch?

Zuerst soll ein neues Programmiermodell 100 neue Aufgaben mit ausführbaren Tests bearbeiten. Vorgeschlagen sind mindestens 10 Prozentpunkte Vorsprung gegenüber 8B bei einem gepaarten Test mit p < 0,05 und höchstens 5 % abgebrochene Antworten. Andernfalls endet der Versuch vor Änderungen am Kern.

Bei Erfolg werden vier Varianten vorab festgelegt und an 400 anderen Fragen verglichen, davon die Hälfte außerhalb der Programmierung. Verglichen werden 8B allein, das Fachmodell allein, 8B mit Routing und 14B. Weiterarbeit setzt mindestens 5 Prozentpunkte Vorsprung gegenüber 8B bei gepaartem p < 0,05 und höchstens einen Punkt Verlust außerhalb der Programmierung voraus. Gegenüber 14B müssen mindestens dieselbe Trefferzahl, mindestens 15 % weniger Spitzenspeicher und höchstens dieselbe p95-Antwortzeit einschließlich Modellwechsel erreicht werden. Dies sind Vorschläge für einen künftigen Test.

## Früherer Forschungsplan

| Etappe | Aufgabe | Abnahmekriterium |
|---|---|---|
| 01 · Erledigt | [Vier Konfigurationen bei 24 Aufgaben](benchmarks.md). | 96 Antworten bewertet. Die Kriterien für eine größere Wiederholung sind erfüllt. Kein Gewinn bei allgemeinen Fragen. |
| 02 · Vorauswahl | Fähigkeiten und Kosten je Modul beschreiben. Die Vorauswahl mit dem Aufruf aller registrierten Funktionen vergleichen. | Weniger unnötige Aufrufe. Auf zurückgehaltenen Daten werden keine zusätzlichen benötigten Quellen übersehen und der Anteil vollständig richtiger Antworten bleibt mindestens gleich. |
| 03 · Einfluss der Daten | Bei unveränderter Frage jeweils eine Beobachtung ändern. Richtige, fehlende und widersprüchliche Einträge vergleichen. | Sachgerechte Änderungen, Fehler durch falsche Einträge und Rückschritte bei allgemeinen Fragen sind getrennt ausgewiesen. |
| 04 · Übertragbarer Speicher | Quelle, Ablaufdatum und Version speichern. Modell wechseln, Anwendung neu starten und einzelne Rechte entziehen. | Das neue Modell erhält aktuelle, freigegebene Fakten. Abgelaufene, gesperrte und fremde Einträge gelangen nicht in den Kontext. |
| 05 · Konfigurierbare Systeme | Eine unabhängige Laufzeitumgebung und ein neues Fachmodul über eine Konfigurationsdatei einbinden. | Zwei verschiedene Systeme laufen ohne Kernänderungen oder Nachtraining. Der Ausfall einer Quelle beeinträchtigt die übrigen Komponenten nicht. |

## Entscheidungskriterium

Vor jedem Versuch werden der zulässige Qualitätsverlust und der Ressourcenrahmen festgelegt. Verfehlt das kleinere System eine dieser Vorgaben, bleibt für diese Aufgabe die einfachere Variante im Einsatz. Training, Kalibrierung und Endprüfung nutzen getrennte Daten. Die [Ergebnisse des Prototyps](benchmarks.md) dienen als historischer Bezugspunkt.
