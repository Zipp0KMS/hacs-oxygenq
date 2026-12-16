# Arzt-Wartenummer (Oxygen.queue) für Home Assistant

Zeigt, wie viele Personen beim Arzt noch vor dir sind – für Praxen, die **Oxygen.queue** nutzen (QR-Code auf dem Wartezettel, Link `…oxygenq.com/t/…`). Mit Android-Live-Benachrichtigung, Erinnerung beim Ankommen und automatischem Aufräumen.

## Funktionen

- **Sensor „Personen vor mir“** je Person, mit Nummer, zuletzt aufgerufener Nummer, Ø Minuten pro Patient, geschätzter Restzeit und Raum beim Aufruf
- **Abfrage nur bei aktiver Nummer**: alle 60 s, bei höchstens 1 Person vor dir alle 5 s
- **Live-Benachrichtigung** (Android, Companion-App) mit Phasen und Farben: Warten → Bald dran → Zeit loszugehen → Als Nächstes → Dran (mit Raum). Klingelt nur, wenn es dringender wird; Fortschrittsbalken
- **Leise im Wartezimmer**: in der Praxis-Zone nur „Als Nächstes“ und „Dran“ mit Ton
- **Erinnerung** beim Ankommen in der Praxis-Zone, falls noch keine Nummer gescannt ist
- **Aufräumen**: Nummer wird beendet, wenn du die Zone verlassen hast
- **Teilen**: Link aus Kamera/Google Lens an die Home-Assistant-App teilen → wird übernommen
- **Scan-Karte** mit eigenem Kamera-Scanner (wird automatisch geladen, keine Ressource nötig)
- **Dienste** `arzt_wartenummer.uebernehmen` und `arzt_wartenummer.beenden`

## Installation

### Manuell
1. Ordner `custom_components/arzt_wartenummer` nach `/config/custom_components/` kopieren
2. Home Assistant neu starten

### HACS (nur bei öffentlichem Repository)
HACS → Integrationen → ⋮ → Benutzerdefinierte Repositories → Link zu diesem Repository, Kategorie „Integration“ → installieren → neu starten.

## Einrichtung

Einstellungen → Geräte & Dienste → Integration hinzufügen → **Arzt-Wartenummer**. Eine Einrichtung **je Person**:

| Feld | Bedeutung |
|---|---|
| Person | Wer wartet (braucht einen HA-Benutzer, damit Karte und Teilen die Person erkennen) |
| Benachrichtigungsdienst | `notify.mobile_app_<handy>` |
| Praxis-Zone | Zone um die Praxis (optional; für Erinnerung, Leise, Aufräumen) |
| Vorwarnung / Losgehen | Minuten Restzeit für die Hinweise, 0 = aus |
| Losgehen ohne Restzeit | Personenzahl, solange noch keine Zeit pro Patient bekannt ist |
| Erinnerung, Aufräumen | an/aus und Minuten |
| Link per Teilen übernehmen | an/aus |
| Kanal, Dashboard-Pfad, Farben | Aussehen und Tipp-Aktion der Benachrichtigung |

**Alles außer der Person** lässt sich später unter *Geräte & Dienste → Arzt-Wartenummer → Konfigurieren* ändern; die Änderung gilt sofort.

## Karte

```yaml
type: custom:arzt-wartenummer-card
# entity: sensor.arzt_wartenummer_max_personen_vor_mir   # optional, sonst angemeldeter Benutzer
```

Die Karte zeigt automatisch die Nummer des angemeldeten Benutzers. Mit `?scan=1` an der Dashboard-URL startet der Scanner sofort (z. B. aus einer Benachrichtigung oder einem Widget). Trage den Pfad des Dashboards mit der Karte in den Einstellungen als **Dashboard-Pfad** ein, dann öffnet ein Tipp auf die Benachrichtigung die Karte.

Der Scanner braucht Kamerazugriff (Home-Assistant-App oder https). Ohne BarcodeDetector wird jsQR von cdn.jsdelivr.net nachgeladen.

## Dienste

```yaml
action: arzt_wartenummer.uebernehmen
data:
  url: https://public.oxygenq.com/t/AbCdEf123
  entity_id: sensor.arzt_wartenummer_max_personen_vor_mir   # oder config_entry_id / user_id; bei nur einer Person nicht nötig
```

```yaml
action: arzt_wartenummer.beenden
data:
  entity_id: sensor.arzt_wartenummer_max_personen_vor_mir
```

## Hinweise

- Inoffiziell, nicht von Oxygen.queue. Nutzt die öffentliche Websocket-Schnittstelle von `public.oxygenq.com`, die sich jederzeit ändern kann.
- Die Restzeit ist eine Schätzung aus den heutigen Aufrufen.
- Live-Benachrichtigungen sind für Android gedacht; iOS zeigt eine normale Benachrichtigung.
