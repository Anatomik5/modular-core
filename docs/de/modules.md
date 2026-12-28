[Русский](../modules.md) · [English](../en/modules.md) · **Deutsch** · [简体中文](../zh-CN/modules.md)

[Übersicht](README.md)  ·  [Fahrplan](roadmap.md)  ·  [Architektur](architecture.md)  ·  **Module**  ·  [Messwerte](benchmarks.md)  ·  [Mitwirken](contributing.md)

> [!NOTE]
> Diese Seite wurde mithilfe von KI aus dem Russischen übersetzt. Bei Unklarheiten gilt die [russische Originalfassung](../modules.md).

# Module einbinden

Diese Abfrage erkennt genau einen Fragetext. Nach dem Entfernen der Funktion erhält das Modell wieder die ursprüngliche Frage. Der Kern bleibt unverändert.

```python
import json
from modular_core import Pipeline, Result

def stock(question):
    if question == "Wie viele Befestigungen enthält das Set K7?":
        return Result("fact", "kit.fasteners", "12", "K7 / inventory")

app = Pipeline(tools=False)
app.hub.mount("stock", stock)
query = "Wie viele Befestigungen enthält das Set K7?"
packet = app.inspect(query).packet
assert json.loads(packet.records[0])["value"] == "12"
app.hub.remove("stock")
assert app.inspect(query).prompt == query
```

## Schnittstelle

Mit `mount` registrieren Sie eine vertrauenswürdige Funktion, die eine Zeichenkette entgegennimmt. Sie liefert ein `Result`, ein Wörterbuch gemäß [Schema](../expert-result-v1.schema.json) oder bei fehlenden Daten `None`. Die Anwendung vergibt den Quellnamen. Die Funktion läuft mit den Rechten der Anwendung.

| Feld | Bedeutung |
|---|---|
| `kind` | `fact`, `calculation`, `observation` oder `inference` |
| `key` | Bedeutung des Werts, etwa `image.mean`. Gleiche Schlüssel lösen eine Konfliktprüfung aus. |
| `value` | Zeichenkette mit höchstens 100 UTF-8-Bytes |
| `basis` | Quelle oder Methode, höchstens 200 UTF-8-Bytes |
| `confidence` | Zwischen 0 und 1 oder `None` bei unbekannter Zuverlässigkeit |
| `vector` | Optionaler Python-Anhang mit Angabe des Vektorraums. Entfällt in JSON. |

Namen und Schlüssel beginnen mit einem kleinen ASCII-Buchstaben. Danach sind weitere kleine ASCII-Buchstaben, Ziffern, Punkte, Bindestriche und Unterstriche erlaubt. Höchstlänge 31 Zeichen. Das Modul `tools` belegt standardmäßig einen von zwölf Plätzen. Mit `Pipeline(tools=False)` stehen alle zwölf zur Verfügung.

## Bild und Berührung

Das [Sensorbeispiel](../../examples/sensors.py) berechnet die mittlere Helligkeit einkanaliger 8-Bit-Pixel. Für die Objekterkennung wäre ein eigenes Modul erforderlich.

Ein Simulationsschritt aktualisiert Temperatur, Belastung und Anpassung des Fingers. Alle Größen sind dimensionslos. Die festgelegte Kostenfunktion lautet `t² + 0.5 × load²`. Die Intensität entspricht der Kontaktkraft. Unbehagen und Schmerz bleiben unbekannt. Die Signale erlauben keine Rückschlüsse auf subjektives Erleben oder die Gesundheit eines Menschen. Tauschen Sie die Beobachtung bei jeder Zustandsänderung aus.

## Andere Laufzeitumgebung

Übergeben Sie an `Pipeline(models=...)` ein Objekt mit der Methode `complete(alias, system, prompt, max_tokens=96)`. Das Ergebnis ist ein Wörterbuch mit der Zeichenkette `text` und dem Feld `stop` mit dem Wert `eos` oder `limit`. Nur abgeschlossene Antworten sind als Plan zulässig. `planner` wählt das Planungsmodell, `answer(question, writer="...")` das Antwortmodell. Prüfen Sie Offlinebetrieb, Freigabe der Ressourcen und Limits gesondert.

Für `Packet.vectors([space])` müssen die Fingerabdrücke von Gewichten und Laufzeitumgebung, Dimension und Extraktionsverfahren übereinstimmen. Das Standardmodell erhält nur Text.

## Drei optionale Fachmodule

Mit `--specialists` ergänzen Sie die Standardkonfiguration um drei lokale Funktionen. Die Einträge lassen sich ohne Modellgewichte prüfen. Der Schalter ist mit `--plain` nicht kombinierbar.

```sh
python -m modular_core "Convert 9 KiB to bytes." --specialists
python -m modular_core "Increase 80 by 15%." --specialists
python -m modular_core "How many minutes between 08:40 and 10:12?" --specialists
```

Die Umrechnung unterstützt metrische Längen und Massen, Zeit und binäre Speichergrößen. Die Prozentrechnung umfasst Anteile, Erhöhungen, Verringerungen und relative Änderungen. Ein Tageswechsel muss ausdrücklich angegeben werden. Die Operanden sind nicht negativ. Die Regeln erkennen eine begrenzte Auswahl englischer und russischer Formulierungen. Ohne Treffer liefert die Funktion `None`. Unter `packet.records` sehen Sie die übermittelten Einträge.

```python
from modular_core import Pipeline
from modular_core.experts.specialists import install

app = Pipeline()
install(app.hub)
packet = app.inspect("Increase 80 by 15%.").packet
assert len(packet.records) == 1
app.hub.remove("percentages")
assert not app.inspect("Increase 80 by 15%.").packet.records
```

## Freie Formulierungen und Ergebnisprüfung

Erstellen Sie eine `GuidedPipeline` oder führen Sie dieses Beispiel aus. Ohne `--models` zeigt der Befehl die erkannte Aufgabe, die Argumente und den Datensatz des Fachmoduls. Mit `--models models.local.toml --writer writer` starten Sie das lokale Modell.

```sh
python -m modular_core.guided "How many centimeters are in a roll of 3.4 m of fabric?"
```

`SemanticRouter` wählt anhand von Wörtern und Kontext ein Fachgebiet. `ArgumentExtractor` ordnet Zahlen und Einheiten ihren Rollen zu und übergibt dem vorhandenen Rechner eine kurze Anfrage. Beide verwenden Regeln für Englisch und Russisch. Bei Mehrdeutigkeit kann der Datensatz fehlen.

```python
from modular_core.guided import GuidedPipeline

app = GuidedPipeline()
request = app.inspect("How many centimeters are in a roll of 3.4 m of fabric?")
assert request.decision["guidance"]["route"] == "units"
check = app.verify(request, "34 cm")
assert check["status"] == "corrected" and "340 cm" in check["text"]
```

`AnswerVerifier` vergleicht das genannte Ergebnis mit einer einzelnen nachvollziehbaren Rechnung. Bei einem eindeutigen Widerspruch gibt er die Rechnung zurück (`corrected`). `supported` bedeutet Übereinstimmung, `uncertain` eine unklare Aussage, `abstain` unzureichende Belege. In diesen drei Fällen bleibt der Text erhalten. Die Prüfung umfasst weder die gesamte Begründung noch das Verständnis der Frage.

`answer()` speichert die ursprüngliche Antwort in `raw_text`, das Ergebnis in `text` und Entscheidung und Grund in `verification`. Eigene Komponenten für `router`, `extractor` oder `verifier` lassen sich einzeln einsetzen. `GuidedPipeline(verifier=None)` deaktiviert die Prüfung. Bestehende Anwendungen mit `Pipeline` bleiben unverändert.
