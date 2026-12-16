# Oxygen.Q Warteschlange für Home Assistant

<img src="custom_components/oxygenq/brand/icon.png" width="96" alt="Oxygen.Q Warteschlange">

[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz) [![Validate](https://github.com/Zipp0KMS/hacs-oxygenq/actions/workflows/validate.yaml/badge.svg)](https://github.com/Zipp0KMS/hacs-oxygenq/actions/workflows/validate.yaml)

Zeigt, wie viele Personen beim Arzt noch vor dir sind – für Praxen mit dem Aufrufsystem **Oxygen.Q** (QR-Code auf dem Wartezettel, Link `…oxygenq.com/t/…`). Mit Android-Live-Benachrichtigung, Erinnerung beim Ankommen und automatischem Aufräumen.

## Funktionen

- **Sensor „Personen vor mir“** je Person: Nummer, zuletzt aufgerufene Nummer, Ø Minuten pro Patient, geschätzte Restzeit, Raum beim Aufruf
- **Binärsensor „In der Praxis“**: eigener Bereich um die gewählte Praxis (Radius einstellbar), Abstand als Attribut
- **Praxisauswahl**: aus der mitgelieferten Liste, automatisch aus der Wartenummer, vorhandene HA-Zone, Adresse (OpenStreetMap) oder Punkt auf der Karte
- **Abfrage nur bei aktiver Nummer**: alle 60 s, bei höchstens 1 Person vor dir alle 5 s
- **Live-Benachrichtigung** (Android, Companion-App) mit Phasen und Farben: Warten → Erste Warnung → Zweite Warnung → Als Nächstes → Dran (mit Raum); klingelt nur, wenn es dringender wird; Fortschrittsbalken
- **Erste und Zweite Warnung** (Minuten vorher, z. B. 60 und 30): praktisch, wenn du die Praxis während der Wartezeit verlässt (Einkaufen, Spazieren, im Auto warten) und rechtzeitig zurück sein willst; 0 = aus
- **Leise in der Praxis**: dort klingeln die Warnungen nicht, nur „Als Nächstes“ und „Dran“ mit Ton
- **Sensoren „Wartezeit“** (Minuten bis zum Aufruf, Attribut `dran_um`) und **„Behandlungszimmer“** (nach dem Aufruf)
- **Erinnerung** beim Ankommen, falls noch keine Nummer gescannt ist
- **Aufräumen**: Nummer wird beendet, wenn du die Praxis verlassen hast
- **Seite „Wartezimmer“** in der Seitenleiste – kein eigenes Dashboard nötig
- **Karte** mit eigenem QR-Scanner, Praxis und Abstand, Einstellungen per Zahnrad; eine oder alle Personen (wird automatisch geladen)
- **Schalter und Zahlen** für Erinnerung, Leise, Erste und Zweite Warnung – auch in eigenen Automationen nutzbar, ohne Neuladen
- **Dienste** `oxygenq.uebernehmen` und `oxygenq.beenden`

## Installation

### HACS
HACS → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/Zipp0KMS/hacs-oxygenq`, Typ *Integration* → **Oxygen.Q Warteschlange** installieren → Home Assistant neu starten.

### Manuell
Ordner `custom_components/oxygenq` nach `/config/custom_components/` kopieren und neu starten.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → Oxygen.Q Warteschlange.* Eine Einrichtung **je Person**:

1. **Person** – braucht einen HA-Benutzer (die Karte erkennt darüber die Person)
2. **Praxis** und **Radius**
   - *Praxis aus der Liste* – Lage und Radius sind hinterlegt
   - *Automatisch aus der Wartenummer* – nach dem ersten Scan wird die Praxis erkannt; ist sie unbekannt, erscheint ein Hinweis, einmal die Adresse einzutragen. Danach kennt die Integration die Praxis für alle Personen
   - *Vorhandene Zone* – Lage und Radius aus der Zone
   - *Adresse eingeben* – Suche über OpenStreetMap, danach Lage und Radius auf der Karte prüfen
   - *Punkt auf der Karte* – Lage und Radius direkt wählen
3. **Benachrichtigung** – Handy (`notify.mobile_app_…`), Erste/Zweite Warnung in Minuten (0 = aus), Ersatz-Personenzahl, Leise, Erinnerung, Aufräumen, Kanal, Dashboard-Pfad, Farben

**Alles außer der Person** lässt sich später unter *Konfigurieren* ändern (*Praxis ändern* bzw. *Benachrichtigung und Zeiten*); die Änderung gilt sofort.

### Praxis zur Liste hinzufügen
Die Liste steht in `custom_components/oxygenq/praxen.json` (Name, Adresse, Lage, Radius, optional `system_id`). Die `system_id` einer Praxis zeigt der Sensor als Attribut, sobald eine Wartenummer aktiv ist. Neue Praxen gern per Issue oder Pull Request melden.

## Seite „Wartezimmer“

Nach der Einrichtung erscheint in der Seitenleiste **Wartezimmer**. Dort stehen alle eingerichteten Personen untereinander (die eigene zuerst) – mit Scanner, Stand, Praxis, Abstand und Einstellungen. Ist kein Dashboard-Pfad eingetragen, öffnet ein Tipp auf die Benachrichtigung diese Seite.

## Karte

```yaml
type: custom:oxygenq-card
# entity: sensor.oxygen_q_max_personen_vor_mir   # eine bestimmte Person
# alle: true                                      # alle Personen untereinander
# einstellungen: false                            # Zahnrad ausblenden
```

Ohne `entity`/`alle` zeigt die Karte die Person des angemeldeten Benutzers. Das Zahnrad öffnet Erinnerung, Leise (an/aus) sowie Erste und Zweite Warnung (in 5-Minuten-Schritten, „aus“ = 0).

Mit `?scan=1` an der URL startet der Scanner sofort (für die eigene Person). Der Scanner braucht Kamerazugriff (HA-App oder https); ohne BarcodeDetector wird jsQR von cdn.jsdelivr.net geladen.

## Dienste

```yaml
action: oxygenq.uebernehmen
data:
  url: https://public.oxygenq.com/t/AbCdEf123
  entity_id: sensor.oxygen_q_max_personen_vor_mir   # oder config_entry_id / user_id; bei nur einer Person nicht nötig
```

```yaml
action: oxygenq.beenden
data:
  entity_id: sensor.oxygen_q_max_personen_vor_mir
```

## Hinweise

- Inoffiziell, nicht vom Hersteller von Oxygen.Q. Nutzt die öffentliche Schnittstelle von `public.oxygenq.com`, die sich jederzeit ändern kann.
- Die Restzeit ist eine Schätzung aus den heutigen Aufrufen.
- Adresssuche: © OpenStreetMap-Mitwirkende (Nominatim), nur bei der Einrichtung.
- Der Bereich „In der Praxis“ nutzt den Standort der Person (Companion-App); er ersetzt keine HA-Zone und legt keine an.
- Live-Benachrichtigungen sind für Android gedacht; iOS zeigt eine normale Benachrichtigung.
