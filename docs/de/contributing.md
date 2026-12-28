[Русский](../../CONTRIBUTING.md) · [English](../en/contributing.md) · **Deutsch** · [简体中文](../zh-CN/contributing.md)

[Übersicht](README.md)  ·  [Fahrplan](roadmap.md)  ·  [Architektur](architecture.md)  ·  [Module](modules.md)  ·  [Messwerte](benchmarks.md)  ·  **Mitwirken**

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../../CONTRIBUTING.md).

# Mitwirken

Beginnen Sie mit einem reproduzierbaren Fehler oder einer messbaren Einschränkung. Beschreiben Sie im Ticket ein minimales Beispiel, das erwartete Verhalten, den Änderungsumfang und die Prüfschritte. Entfernen Sie persönliche Daten, Modellpfade und Zugangsdaten.

## Passende Beiträge

- Weniger Ressourcenverbrauch bei vergleichbarer Qualität.
- Bessere Antworten für eine überprüfbare Aufgabenklasse.
- Einfacheres Austauschen oder Entfernen einer Komponente.
- Korrekturen bei der Weiterleitung und Trennung von Daten.

Fachregeln gehören in die Module. Die Einbindung eines Anbieters darf weder Sonderfälle im Datenbus noch verdeckte Netzwerkzugriffe oder ein verpflichtendes Nachtraining erfordern.

## Vor dem Schließen eines Tickets

1. Reproduzieren Sie den Fehler vor der Korrektur. Ergänzen Sie einen Regressionstest und einen Kontrollfall, in dem das Modul keine Antwort liefern soll.
2. Führen Sie `python -m unittest discover -s tests` aus und prüfen Sie das Verhalten bei deaktiviertem Modul.
3. Gleichen Sie die Änderung mit dem ursprünglichen Auftrag ab und prüfen Sie das Ergebnis unabhängig mit neuen Eingaben.
4. Verlinken Sie die Änderung und dokumentieren Sie die Ergebnisse. Eröffnen Sie ein Folgeticket nur für einen reproduzierbaren Fehler.

Legen Sie vor Qualitätsvergleichen Modellgewichte, Startparameter, Fragen und Bewertung fest. Trennen Sie Training, Kalibrierung und Endprüfung. Vergleichen Sie identische Eingaben mit einem einzelnen Modell. Berücksichtigen Sie Verschlechterungen, Wechselzeiten und den Speicherbedarf der Gewichte. Korrigierte Beispiele bleiben im Regressionstest.

Halten Sie die vier Sprachfassungen und ihre Querverweise aktuell. Behalten Sie die Übersetzungshinweise in der deutschen und chinesischen Fassung bei.
