# Rackplan

Patchplan für einen Switch (vorgegeben: Brocade/Ruckus ICX7250-48P, andere Modelle über `switches.json`) mit je einem 24-Port-Patchpanel oben und unten.
Eine kleine lokale Web-App: ein Python-Dienst (nur Standardbibliothek) liefert eine HTML-Seite aus und speichert in eine JSON-Datei.

![Übersicht mit Demo-Daten](docs/overview.png)

## Start

```sh
python3 rackplan.py            # öffnet den Browser, wenn eine grafische Sitzung läuft
python3 rackplan.py --no-browser --port 8765 --keep

# ausprobieren mit erfundenen Beispieldaten (Kopie, damit demo-data.json unverändert bleibt)
cp demo-data.json /tmp/demo.json && python3 rackplan.py --data /tmp/demo.json
```

- Lauscht nur auf `127.0.0.1`. Schreibzugriffe brauchen einen eigenen Header, außerdem wird der Host-Header geprüft (Schutz gegen DNS-Rebinding).
- Die Daten liegen in `rackplan-data.json` neben dem Skript. Pro Start wird einmal eine `.bak` angelegt, gespeichert wird atomar.
- Wird die Datei von außen geändert, liest der Dienst sie vor dem nächsten Schreiben neu ein.
- Der Dienst beendet sich, wenn kein Tab mehr offen ist. Mit `--keep` läuft er weiter.

## Funktionen

- Kabel zeichnet man per Ziehen mit der Maus von Port zu Port oder per Klick von Port zu Port im Zieh-Modus (`K`). Ein Klick auf ein Kabel öffnet ein Popup mit Farbe, Länge, Typ und Notiz.
- Ein Klick auf einen Port öffnet dort ein Popup für Raum, A-Nummer, Gerät, Symbol und Notiz (beim Switch Modul/Speed und PoE). Mit den Pfeiltasten wandert es von Port zu Port.
- Pro Port ist nur ein Kabel erlaubt. Seite und Server prüfen das.
- Externe Geräte stehen in einer Tabelle links neben dem Rack.
- Räume haben Farben, zu den Geräten gibt es Material Design Icons (Apache 2.0, eingebettet).
- Kabelliste (`L`) und Räume (`R`) öffnen sich als eigene Fenster. `?` zeigt alle Tastenkürzel.
- Lange Querkabel zwischen Patchpanel und Switch laufen auf einer eigenen Spur dicht am Patchpanel und hinter den anderen Kabeln; die Kabelnummern liegen immer obenauf.
- `T` oder der Knopf mit Sonne/Mond schaltet zwischen automatisch, hell und dunkel um. Der Browser merkt sich die Wahl.
- Gedruckt wird auf 2× A4 quer mit Kleberand und Passmarken. In der Druckansicht lassen sich Rack und Kabelliste einzeln an- und abwählen; nur die Kabelliste ergibt eigene A4-Seiten hochkant mit Raum, Dose, Gerät, Typ, Länge und Notiz.

![Kabel-Popup](docs/popup.png)

## Switch-Modelle

Welcher Switch zwischen den Patchpanels sitzt, wählt man per Klick auf den Switch-Namen oben links (öffnet ein Fenster mit allen Modellen); die Wahl steht in der Datendatei.
Die Modelle stehen in `switches.json`: die ICX7250-48P/-24P und generische Switches mit 5, 8, 8+2 SFP, 16, 24, 24+4 SFP+, 48 und 48+4 SFP+ Ports.
Eigene Modelle kommen in `switches.local.json` (gleiches Format, wird nicht eingecheckt):

```json
{"models": {"mein-switch": {"name": "Mein Switch", "special": ["con"], "groups": [
  {"label": "24 Ports", "count": 24, "rows": 2, "order": "zigzag", "block": 6},
  {"label": "SFP+", "count": 4, "rows": 2, "start": 25, "kind": "SFP+"}]}}}
```

- `groups`: Portblöcke von links nach rechts (höchstens 4). `rows` ist 1 oder 2. Bei `order` steht `zigzag` für oben ungerade und unten gerade, `rows` für oben die erste Hälfte. `block` ist eine Lücke nach so vielen Spalten, `start` die erste Portnummer, `prefix` steht vor der Nummer (z. B. `1/1/`).
- `special`: Sonderports links, möglich sind `con`, `mgmt` und `usb`.
- Kabel an Ports, die das gewählte Modell nicht hat, bleiben gespeichert. Ein gelber Hinweis nennt sie, beim alten Modell erscheinen sie wieder.

## Beschriftungsstreifen

Mit `Beschriftung` (Taste `B`) öffnet sich die Ansicht für die Streifen der Patchpanels.
**PDF speichern** erzeugt direkt ein PDF (A4 hoch, Helvetica, exakte Millimeter); **Drucken** geht über den Browser.

- Ein Feld ist **135,5 mm breit und 6,5 mm hoch** und gilt für **8 Ports** (am Gerät gemessen, in der Ansicht änderbar).
- Ein Patchpanel mit 24 Ports hat 3 Felder: Ports 1–8, 9–16 und 17–24. Einzelne Streifen lassen sich abwählen, etwa zum Nachdrucken.
- Inhalt per Häkchen: Port-Nr., A-Nr., Raum, Gerät; die Raumfarbe als Streifen, als Fläche oder gar nicht. Die Schrift wird bei Bedarf schmaler oder kleiner.
- Für lange Raumnamen gibt es bei den Räumen das Feld „Kürzel“.
- Schnittmarken an jedem Streifen. Der Prüfstrich unten auf der Seite muss 100 mm lang sein (Druck mit 100 %).
