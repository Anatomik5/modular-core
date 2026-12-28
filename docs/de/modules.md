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

## Kleinere Modelle befragen

Kopieren Sie die [Beispielkonfiguration](../../examples/models.example.toml) nach `models.local.toml` und passen Sie die lokalen Pfade an. Im interaktiven Betrieb benötigen Sie `writer` sowie die gewählten Modelle `reasoner` und `coder`. Ohne Konfiguration zeigt der Befehl nur den Plan.

```sh
python -m modular_core.ensemble "Why do shadows change length during the day?"
python -m modular_core.ensemble "Why do shadows change length during the day?" --models models.local.toml
```

`Ensemble` prüft zunächst die Werkzeuge. Liegt ein Ergebnis oder ein Konflikt vor, entfällt die Rückfrage. Sonst wählt `select` nach Schlüsselwörtern, Kosten und Reihenfolge der Registrierung. `--budget 0` deaktiviert Rückfragen, `1` ist voreingestellt und `2` ermöglicht zwei Quellen mit Kosten von je einer Einheit. Der Server lädt die Modelle nacheinander.

```python
from modular_core.ensemble import Ensemble
from modular_core.guided import GuidedPipeline

app = Ensemble()
q = "Why do shadows change length during the day?"
job, = app.plan(q)
assert job.alias == "reasoner"
assert app.remember(job, {"text": "Consider the angle of sunlight.", "stop": "eos"})
assert not app.pending(q)
assert app.inspect(q).decision["ensemble"]["delivered"] == ["reasoner"]
app.buffer.clear()
assert app.inspect(q).prompt == GuidedPipeline().inspect(q).prompt
```

Eine kurze Hypothese gelangt als `inference` auf den Bus. Die Formatprüfung begrenzt die Kontextgröße und garantiert keine inhaltliche Richtigkeit. Die Modelle tauschen keine verborgenen Zustände aus. `AdviceBuffer` speichert bis zu 256 Einträge für eine Sitzung. Bei identischen Anfragen kann ein Hinweis wiederverwendet werden. Ändern Sie beim Austausch der Gewichte `revision` oder leeren Sie den Puffer. Verwenden Sie getrennte Puffer für verschiedene Nutzer.

## Fachmodelle zulassen

`QualifiedPipeline` wählt vor der Generierung ein Modell. Bei Mehrdeutigkeit oder fehlender Zulassung bleibt die Anfrage beim Basismodell. Die Modelle werden nacheinander geladen. Die Auswahl lässt sich ohne Gewichte prüfen.

```sh
python -m modular_core.qualified "What does Python print(1+2) output?" --profile benchmarks/study05/profile.json
```

Zum Generieren ergänzen Sie `--models models.local.toml` und tragen die [lokalen Pfade](../../examples/models.example.toml) ein. Das Profil aus Versuch 05 lässt nur `eight` zu. Die SHA-256-Prüfung bindet die Bewertung an bestimmte Gewichte. Nach einem Modellwechsel ist eine neue Prüfung erforderlich.

Vergleichen Sie alle Kandidaten pro Gebiet mit dem Basismodell anhand derselben acht Fragen in gleicher Reihenfolge. Erforderlich sind fünf richtige Antworten, mindestens zwei Punkte Vorsprung und höchstens ein Verlust. Bei Punktgleichheit zählen weniger Verluste, geringerer gemessener Speicherbedarf und dann der Alias. Das Beispiel verwendet fiktive Bewertungen.

```python
from modular_core.qualified import QualifiedPipeline, qualify

profile = qualify(
    base="general",
    peaks={"general": 4600, "specialist": 4300},
    budget_mib=7500,
    scores={"code": {
        "general":    [1, 0, 0, 1, 0, 0, 1, 0],
        "specialist": [1, 1, 0, 1, 1, 0, 1, 0],
    }},
)
pipeline = QualifiedPipeline(profile)
assert pipeline.route("Python: print(len([]))").alias == "specialist"
assert pipeline.route("Why is the sky blue?").alias == "general"
```

Gemessene Spitzenwerte dienen der Vorauswahl. Windows begrenzt den Prozess. Regeln erkennen Fachgebiete. Eigene Funktionen lassen sich über `roles` zuordnen. Die abschließende Testreihe darf die Auswahl nicht beeinflussen.
