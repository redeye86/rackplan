# Rackplan

Patchplan für einen Brocade/Ruckus ICX7250-48P mit je einem 24-Port-Patchpanel oben und unten.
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

- Kabel zeichnet man per Klick von Port zu Port. Ein Klick auf ein Kabel öffnet ein Popup mit Farbe, Länge, Typ und Notiz.
- Pro Port ist nur ein Kabel erlaubt. Seite und Server prüfen das.
- Externe Geräte stehen in einer Tabelle links neben dem Rack.
- Räume haben Farben, zu den Geräten gibt es Material Design Icons (Apache 2.0, eingebettet).
- Die Kabelliste lässt sich mit der Taste `L` ein- und ausblenden. `?` zeigt alle Tastenkürzel.
- Gedruckt wird auf 2× A4 quer mit Kleberand und Passmarken.

![Kabel-Popup](docs/popup.png)
