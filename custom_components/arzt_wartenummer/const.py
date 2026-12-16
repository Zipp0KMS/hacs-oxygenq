"""Konstanten für Arzt-Wartenummer (Oxygen.queue)."""
from __future__ import annotations

import logging
import re

DOMAIN = "arzt_wartenummer"
LOGGER = logging.getLogger(__package__)
VERSION = "0.1.0"

WS_URL = "wss://public.oxygenq.com/websocket"
RE_TICKET = re.compile(r"https?://[^\s]*oxygenq\.com/t/([A-Za-z0-9]+)")
RE_TICKET_ID = re.compile(r"oxygenq\.com/t/([A-Za-z0-9]+)")

CARD_URL = "/arzt_wartenummer/arzt-wartenummer-card.js"

# Einrichtung (data) – im Nachgang über "Konfigurieren" änderbar (options überschreiben data)
CONF_PERSON = "person"
CONF_NOTIFY = "notify_service"
CONF_ZONE = "zone"

# Optionen
CONF_VORWARNUNG = "vorwarnung_min"
CONF_LOSGEHEN = "losgehen_min"
CONF_PERSONEN_ERSATZ = "personen_ersatz"
CONF_LEISE = "leise_in_zone"
CONF_ERINNERUNG = "erinnerung"
CONF_ERINNERUNG_MIN = "erinnerung_min"
CONF_AUFRAEUMEN_MIN = "aufraeumen_min"
CONF_TEILEN = "teilen"
CONF_KANAL = "kanal"
CONF_PFAD = "dashboard_pfad"
CONF_FARBE_WARTEN = "farbe_warten"
CONF_FARBE_STUNDE = "farbe_stunde"
CONF_FARBE_LOS = "farbe_los"
CONF_FARBE_NAECHSTER = "farbe_naechster"
CONF_FARBE_DRAN = "farbe_dran"

DEFAULTS: dict[str, object] = {
    CONF_VORWARNUNG: 60,
    CONF_LOSGEHEN: 30,
    CONF_PERSONEN_ERSATZ: 4,
    CONF_LEISE: True,
    CONF_ERINNERUNG: True,
    CONF_ERINNERUNG_MIN: 2,
    CONF_AUFRAEUMEN_MIN: 10,
    CONF_TEILEN: True,
    CONF_KANAL: "Arzt Live",
    CONF_PFAD: "",
    CONF_FARBE_WARTEN: "#8AB4E8",
    CONF_FARBE_STUNDE: "#F2D06B",
    CONF_FARBE_LOS: "#F5A962",
    CONF_FARBE_NAECHSTER: "#E88B8B",
    CONF_FARBE_DRAN: "#7BC98A",
}

SCAN_NORMAL = 60  # Sekunden
SCAN_SCHNELL = 5  # bei höchstens 1 Person vor mir

RANG = {"keine": -1, "warten": 0, "stunde": 1, "los": 2, "naechster": 3, "dran": 4}

SERVICE_UEBERNEHMEN = "uebernehmen"
SERVICE_BEENDEN = "beenden"
ATTR_URL = "url"
ATTR_USER_ID = "user_id"
ATTR_ENTRY_ID = "config_entry_id"
