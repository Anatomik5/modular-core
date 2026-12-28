[Русский](../architecture.md) · [English](../en/architecture.md) · **Deutsch** · [简体中文](../zh-CN/architecture.md)

[Übersicht](README.md)  ·  [Fahrplan](roadmap.md)  ·  **Architektur**  ·  [Module](modules.md)  ·  [Messwerte](benchmarks.md)  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../architecture.md).

# Architektur und lokale Ausführung

```mermaid
flowchart LR
    Q["Frage"] --> T["Eingebaute Operationen"]
    T --> V["Prüfung"]
    Q --> E["Eingebundene Funktionen"]
    E --> B["Datenbus"]
    V --> B
    Q --> C["Kontextaufbau"]
    B --> C
    C --> W["Antwortmodell"]
    W --> A["Antwort"]
```

## Ablauf einer Anfrage

1. Die [Anwendung](../../modular_core/pipeline.py) akzeptiert eine Zeile mit bis zu 200 UTF-8-Bytes. Der Filter erkennt bestimmte Hinweise auf private Daten und reservierte Trennzeichen. Er garantiert keine Anonymität.
2. Das eingebaute Modul `tools` wählt die Operation aus. Reichen die Regeln nicht aus, kann ein konfiguriertes Planungsmodell einen Ausdruck oder eine Kennung vorschlagen. Die Anwendung prüft den Bezug zur Anfrage, die Operanden und die zulässigen Operationen. Sie kann das Ergebnis annehmen, neu berechnen oder verwerfen.
3. Der Datenbus ruft die registrierten Funktionen nacheinander auf. Jede entscheidet selbst, ob sie passende Daten hat. Scheitert eine Funktion, arbeiten die übrigen weiter. Bei widersprüchlichen Werten zum selben Schlüssel entfallen alle zugehörigen Einträge. Bei Platzmangel zählt die Reihenfolge der Registrierung.
4. Frage, JSON-Einträge und Hinweise dürfen zusammen 1100 Byte belegen. Der Rechenhinweis beansprucht nur dann Platz, wenn ein Eintrag von `tools` ankommt. Ohne Einträge erhält das Modell die ursprüngliche Frage.
5. `inspect().prompt` zeigt die Eingabe des Antwortmodells. `packet.records` und `packet.skipped` zeigen zugestellte und übersprungene Einträge. Das Modell kann korrekte Daten falsch wiedergeben. Der fertige Text wird bisher nicht geprüft.

## Speicher und Modellwechsel

![Ein aktiver Server](slot.svg)

Jede Anfrage erhält einen eigenen Datenbus im RAM. Für dauerhafte Speicherung kann die Anwendung einen separaten `MemoryBus` mit `SQLiteStore` einrichten und Lese- oder Schreibrechte je Bereich vergeben. Die Daten bleiben beim Modellwechsel erhalten. Protokollierung und Abruf früherer Inhalte übernimmt die Anwendung. SQLite speichert Klartext.

## GGUF unter Windows starten

Kopieren Sie die [Beispielkonfiguration](../../examples/models.example.toml) als `models.local.toml` ins Stammverzeichnis. Geben Sie die Pfade zu einer vertrauenswürdigen Version von `llama-server.exe` und den GGUF-Dateien relativ zur Konfigurationsdatei an. Für die ersten beiden Befehle brauchen Sie `server` und `models.writer`, für den dritten zusätzlich `models.planner`.

```powershell
python -m modular_core "What is 17 * 23?" --models models.local.toml
python -m modular_core "What is 17 * 23?" --models models.local.toml --plain
python -m modular_core "A box held 46 cards. We removed 13. How many are left?" --models models.local.toml --planner planner
```

Der erste Befehl verwendet Module, der zweite sendet die Frage direkt, der dritte erlaubt die Planung. Mit `--writer` wählen Sie ein anderes Antwortmodell. Jeder Kommandozeilenaufruf öffnet einen eigenen Modellpool.

**Ressourcen.** Pro Python-Interpreter ist ein Server aktiv. Ein Windows-Job begrenzt Server und Startprozess zusammen auf 50 % CPU und 512 MiB zugesicherten Speicher (Commit). Die GPU bleibt deaktiviert. Eingeblendete Gewichtsdateien und die Anwendung benötigen zusätzlichen RAM.

Der [Adapter](../../modular_core/runtime/gguf.py) verwendet `127.0.0.1` mit zufälligem Port und temporärem Zugangsschlüssel. Der Server muss unter anderem `--offline`, `--device none`, `--reasoning off` und `--no-webui` unterstützen. Pro Modell ist eine GGUF-Datei vorgesehen. Der Kontext umfasst 512 Token. Die Bytegrenze garantiert nicht, dass der Text nach der Tokenisierung hineinpasst.

## Projektstruktur

| Pfad | Aufgabe |
|---|---|
| `modular_core/core/` | Datenbus, Speicher, Cache und Ergebnisformat |
| `modular_core/experts/` | Berechnungen, Kalender, Lagerbestand und Fingermodell |
| `modular_core/routing/` | Auswahl und Prüfung von Operationen |
| `modular_core/pipeline.py` | Zusammensetzung der Anwendung und des Kontexts |
| `modular_core/runtime/` | GGUF-Ladevorgang und Windows-Limits |
| `examples/` | Sensorbeispiel und Musterkonfiguration |
| `tests/` | Offline-Tests ohne Modelldateien |
| `benchmarks/` | Früherer Modellvergleich |
