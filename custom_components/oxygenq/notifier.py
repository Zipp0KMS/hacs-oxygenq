"""Live-Benachrichtigung, Praxis-Geofence, Erinnerung, Aufräumen und Teilen-Empfang."""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance

from .const import (
    PANEL_PFAD,
    CONF_AUFRAEUMEN_MIN,
    CONF_ERINNERUNG,
    CONF_ERINNERUNG_MIN,
    CONF_FARBE_DRAN,
    CONF_FARBE_LOS,
    CONF_FARBE_NAECHSTER,
    CONF_FARBE_STUNDE,
    CONF_FARBE_WARTEN,
    CONF_KANAL,
    CONF_LEISE,
    CONF_LOSGEHEN,
    CONF_NOTIFY,
    CONF_PERSON,
    CONF_PERSONEN_ERSATZ,
    CONF_PFAD,
    CONF_TEILEN,
    CONF_LAT,
    CONF_LON,
    CONF_PRAXIS_ID,
    CONF_PRAXIS_MODUS,
    CONF_PRAXIS_NAME,
    CONF_RADIUS,
    CONF_VORWARNUNG,
    CONF_ZONE,
    DEFAULTS,
    DOMAIN,
    LOGGER,
    MODUS_ADRESSE,
    MODUS_AUTO,
    MODUS_KARTE,
    MODUS_LISTE,
    MODUS_ZONE,
    NAME,
    RADIUS_STANDARD,
    RANG,
    RE_TICKET,
)
from .coordinator import ArztCoordinator
from .praxen import Praxisverzeichnis


def wert(entry: ConfigEntry, key: str) -> Any:
    """Option > Einrichtung > Standard."""
    if key in entry.options:
        return entry.options[key]
    if key in entry.data:
        return entry.data[key]
    return DEFAULTS.get(key)


def user_id_von(hass: HomeAssistant, person: str | None) -> str | None:
    """Benutzer-ID einer Person."""
    st = hass.states.get(person) if person else None
    return st.attributes.get("user_id") if st else None


class ArztNotifier:
    """Alles, was sonst Automationen erledigt hätten."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        coordinator: ArztCoordinator,
        verzeichnis: Praxisverzeichnis,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.c = coordinator
        self.verz = verzeichnis
        self.signal = f"{DOMAIN}_ort_{entry.entry_id}"
        self._gemeldet: set[str] = set()
        self.tag = f"oxygenq_{entry.entry_id[:8]}"
        self.phase_vorher = "keine"
        self.start = 0
        self._dran = False
        self._unsubs: list[Callable[[], None]] = []
        self._timer_erinnerung: CALLBACK_TYPE | None = None
        self._timer_aufraeumen: CALLBACK_TYPE | None = None
        self._war_in_zone: bool | None = None

    # ---------- Einrichtung ----------
    @property
    def person(self) -> str:
        return wert(self.entry, CONF_PERSON)

    def ort(self) -> dict[str, Any] | None:
        """Lage der Praxis: {name, latitude, longitude, radius} oder None."""
        modus = wert(self.entry, CONF_PRAXIS_MODUS) or MODUS_AUTO
        radius_opt = int(wert(self.entry, CONF_RADIUS) or 0)
        p: dict[str, Any] | None = None
        if modus == MODUS_LISTE:
            p = self.verz.nach_id(wert(self.entry, CONF_PRAXIS_ID))
        elif modus == MODUS_ZONE:
            zid = wert(self.entry, CONF_ZONE)
            z = self.hass.states.get(zid) if zid else None
            if z and z.attributes.get("latitude") is not None:
                p = {
                    "name": z.name,
                    "latitude": z.attributes["latitude"],
                    "longitude": z.attributes["longitude"],
                    "radius": z.attributes.get("radius", RADIUS_STANDARD),
                }
        elif modus in (MODUS_ADRESSE, MODUS_KARTE):
            lat, lon = wert(self.entry, CONF_LAT), wert(self.entry, CONF_LON)
            if lat is not None and lon is not None:
                p = {"name": wert(self.entry, CONF_PRAXIS_NAME) or "Praxis", "latitude": lat, "longitude": lon}
        else:  # automatisch aus dem Ticket
            p = self.verz.nach_system(self.c.system_id)
        if not p:
            return None
        return {
            "name": p.get("name") or "Praxis",
            "latitude": float(p["latitude"]),
            "longitude": float(p["longitude"]),
            "radius": radius_opt or int(p.get("radius") or RADIUS_STANDARD),
        }

    def abstand(self) -> float | None:
        """Abstand der Person zur Praxis in Metern."""
        o = self.ort()
        st = self.hass.states.get(self.person)
        if not o or not st:
            return None
        pos = self._position(st)
        if not pos:
            return None
        return distance(pos[0], pos[1], o["latitude"], o["longitude"])

    def _position(self, st: Any) -> tuple[float, float] | None:
        """Koordinaten der Person; sonst der neueste GPS-Tracker der Person."""
        lat, lon = st.attributes.get("latitude"), st.attributes.get("longitude")
        if lat is not None and lon is not None:
            return float(lat), float(lon)
        beste = None
        for tid in st.attributes.get("device_trackers") or []:
            t = self.hass.states.get(tid)
            if not t or t.attributes.get("latitude") is None or t.attributes.get("longitude") is None:
                continue
            if beste is None or t.last_updated > beste.last_updated:
                beste = t
        if beste is None:
            return None
        return float(beste.attributes["latitude"]), float(beste.attributes["longitude"])

    def tracker(self) -> list[str]:
        """Person und ihre Tracker (für Änderungs-Listener)."""
        st = self.hass.states.get(self.person)
        return [self.person, *((st.attributes.get("device_trackers") or []) if st else [])]

    def starten(self) -> None:
        self._unsubs.append(self.c.async_add_listener(self._bei_daten))
        self._war_in_zone = self._in_zone()
        self._unsubs.append(async_track_state_change_event(self.hass, self.tracker(), self._bei_zone))
        # Immer horchen – der Schalter "Teilen" wird beim Ereignis geprüft (änderbar ohne Neuladen)
        self._unsubs.append(self.hass.bus.async_listen("mobile_app.share", self._bei_teilen))

    def stoppen(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()
        for t in (self._timer_erinnerung, self._timer_aufraeumen):
            if t:
                t()

    # ---------- Helfer ----------
    def _in_zone(self) -> bool:
        o = self.ort()
        a = self.abstand()
        return bool(o and a is not None and a <= o["radius"])

    def _senden(self, title: str | None, message: str, data: dict[str, Any]) -> None:
        dienst = str(wert(self.entry, CONF_NOTIFY) or "")
        domain, _, name = dienst.partition(".")
        if domain != "notify" or not name:
            LOGGER.warning("Kein gültiger Benachrichtigungsdienst eingestellt: %s", dienst)
            return
        payload: dict[str, Any] = {"message": message, "data": data}
        if title:
            payload["title"] = title
        self.hass.async_create_task(self.hass.services.async_call("notify", name, payload))

    def _loeschen(self) -> None:
        self._senden(None, "clear_notification", {"tag": self.tag})

    def _klick(self, scan: bool = False) -> dict[str, Any]:
        # Leer = eigene Seite "Wartezimmer" in der Seitenleiste
        pfad = str(wert(self.entry, CONF_PFAD) or "").strip() or PANEL_PFAD
        return {"clickAction": pfad + ("?scan=1" if scan else "")}

    def _phase(self, d: dict[str, Any], in_zone: bool) -> str:
        n = d.get("ahead")
        n = 99 if n is None else int(n)
        eta = d.get("eta_minutes")
        vor = int(wert(self.entry, CONF_VORWARNUNG) or 0)
        los = int(wert(self.entry, CONF_LOSGEHEN) or 0)
        ersatz = int(wert(self.entry, CONF_PERSONEN_ERSATZ) or 0)
        if d.get("state") == "called":
            return "dran"
        if n <= 1:
            return "naechster"
        if in_zone and wert(self.entry, CONF_LEISE):
            return "warten"
        if eta is not None:
            if los and eta <= los:
                return "los"
            if vor and eta <= vor:
                return "stunde"
            return "warten"
        if ersatz and n < ersatz:
            return "los"
        return "warten"

    # ---------- Live-Benachrichtigung ----------
    @callback
    def _bei_daten(self) -> None:
        if not self.c.last_update_success:
            return
        d = self.c.data
        if d is not None and self.c.system_id:
            self._praxis_pruefen(self.c.system_id)
        if d is None:
            if self.phase_vorher != "keine" and not self._dran:
                self._loeschen()
            self.phase_vorher = "keine"
            self.start = 0
            self._dran = False
            return

        n = int(d.get("ahead") or 0)
        phase = self._phase(d, self._in_zone())
        if self.phase_vorher == "keine" or self.start == 0 or n > self.start:
            self.start = n
        neu = RANG[phase] > RANG[self.phase_vorher]

        farben = {
            "warten": wert(self.entry, CONF_FARBE_WARTEN),
            "stunde": wert(self.entry, CONF_FARBE_STUNDE),
            "los": wert(self.entry, CONF_FARBE_LOS),
            "naechster": wert(self.entry, CONF_FARBE_NAECHSTER),
            "dran": wert(self.entry, CONF_FARBE_DRAN),
        }
        farbe = farben[phase]
        ticket = d.get("ticket") or "?"
        raum = d.get("room") or ""
        p_max = max(self.start, 1)
        prog = p_max if phase == "dran" else max(p_max - n, 0)

        if phase == "dran":
            titel = f"🩺 Du bist dran{': ' + raum if raum else ''}!"
            chip = "dran!"
        elif phase == "naechster":
            titel = "⏳ Du bist als Nächstes dran"
            chip = "gleich"
        elif phase == "los":
            titel = f"🚶 Zeit loszugehen – noch {n} vor dir"
            chip = f"noch {n}"
        elif phase == "stunde":
            titel = f"⏰ Bald dran – noch {n} vor dir"
            chip = f"noch {n}"
        else:
            titel = f"Arzt {ticket}: noch {n} vor dir"
            chip = f"noch {n}"

        if phase == "dran":
            text = f"{ticket} wurde aufgerufen{' – bitte in ' + raum if raum else ''}."
        else:
            zeilen = []
            eta = d.get("eta_minutes")
            if eta is not None:
                h, m = divmod(int(eta), 60)
                um = (dt_util.now() + timedelta(minutes=int(eta))).strftime("%H:%M")
                zeilen.append(f"Dran ca. {um} Uhr ({f'{h} Std. ' if h else ''}{m} Min.)")
            lc = d.get("last_call_time")
            lc_txt = ""
            if lc:
                zeit = dt_util.parse_datetime(lc)
                if zeit:
                    lc_txt = f" um {dt_util.as_local(zeit).strftime('%H:%M')} Uhr"
            zeilen.append(f"Zuletzt aufgerufen: {d.get('last_call') or '–'}{lc_txt}")
            text = "\n".join(zeilen)

        data = {
            "tag": self.tag,
            "channel": wert(self.entry, CONF_KANAL),
            "live_update": True,
            "sticky": True,
            "alert_once": not neu,
            "critical_text": chip,
            "importance": "high",
            "priority": "high",
            "ttl": 0,
            "notification_icon": "mdi:stethoscope",
            "color": farbe,
            "notification_icon_color": farbe,
            "progress": prog,
            "progress_max": p_max,
            "progress_indeterminate": False,
            **self._klick(),
        }
        self._senden(titel, text, data)
        self.phase_vorher = phase
        if phase == "dran":
            self._dran = True
            self.hass.async_create_task(self.c.async_beenden())

    def _praxis_pruefen(self, system_id: str) -> None:
        """Praxis zur System-ID merken bzw. auf unbekannte Praxis hinweisen."""
        modus = wert(self.entry, CONF_PRAXIS_MODUS) or MODUS_AUTO
        if self.verz.nach_system(system_id):
            return
        if modus != MODUS_AUTO:
            o = self.ort()
            if o:
                self.hass.async_create_task(
                    self.verz.async_lernen(system_id, {**o, "id": wert(self.entry, CONF_PRAXIS_ID)})
                )
            return
        if system_id in self._gemeldet:
            return
        self._gemeldet.add(system_id)
        self.hass.async_create_task(
            self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "notification_id": f"{DOMAIN}_neue_praxis_{system_id}",
                    "title": f"{NAME}: neue Praxis erkannt",
                    "message": (
                        f"Die Wartenummer von **{self.entry.title}** gehört zu einer Praxis, deren Adresse "
                        "noch nicht bekannt ist. Unter *Einstellungen → Geräte & Dienste → "
                        f"{NAME} → Konfigurieren → Praxis* die Adresse eintragen – "
                        "danach gilt sie auch für alle anderen Personen."
                    ),
                },
            )
        )

    # ---------- Ort: Erinnerung und Aufräumen ----------
    @callback
    def _bei_zone(self, _event: Event) -> None:
        drin = self._in_zone()
        async_dispatcher_send(self.hass, self.signal)
        if drin == self._war_in_zone:
            return
        self._war_in_zone = drin
        for attr in ("_timer_erinnerung", "_timer_aufraeumen"):
            t = getattr(self, attr)
            if t:
                t()
                setattr(self, attr, None)

        if drin and wert(self.entry, CONF_ERINNERUNG) and not self.c.link:
            minuten = int(wert(self.entry, CONF_ERINNERUNG_MIN) or 0)
            self._timer_erinnerung = async_call_later(self.hass, minuten * 60, self._erinnern)
        elif not drin and self.c.link:
            minuten = int(wert(self.entry, CONF_AUFRAEUMEN_MIN) or 0)
            if minuten > 0:
                self._timer_aufraeumen = async_call_later(self.hass, minuten * 60, self._aufraeumen)

    @callback
    def _erinnern(self, _now: Any) -> None:
        self._timer_erinnerung = None
        if not self._in_zone() or self.c.link:
            return
        farbe = wert(self.entry, CONF_FARBE_DRAN)
        klick = self._klick(scan=True)
        data: dict[str, Any] = {
            "tag": f"{self.tag}_erinnerung",
            "channel": "Arzt",
            "timeout": 3600,
            "notification_icon": "mdi:stethoscope",
            "color": farbe,
            "notification_icon_color": farbe,
            **klick,
        }
        if klick:
            data["actions"] = [{"action": "URI", "title": "Jetzt scannen", "uri": klick["clickAction"]}]
        self._senden(
            "🩺 Beim Arzt angekommen",
            "Wartenummer scannen – dann sagt dir Home Assistant, wann du dran bist.",
            data,
        )

    @callback
    def _aufraeumen(self, _now: Any) -> None:
        self._timer_aufraeumen = None
        if self._in_zone() or not self.c.link:
            return
        LOGGER.debug("Zone verlassen – Wartenummer wird beendet")
        self.hass.async_create_task(self.c.async_beenden())

    # ---------- Teilen an die App ----------
    @callback
    def _bei_teilen(self, event: Event) -> None:
        if not wert(self.entry, CONF_TEILEN):
            return
        uid = event.context.user_id
        if not uid or uid != user_id_von(self.hass, self.person):
            return
        text = " ".join(str(v) for v in (event.data.get("url"), event.data.get("text")) if v)
        m = RE_TICKET.search(text)
        if not m:
            return
        self.hass.async_create_task(self.c.async_uebernehmen(m.group(0)))
        self._senden(
            "🩺 Wartenummer übernommen",
            "Du bekommst Bescheid, wenn du bald dran bist.",
            {"tag": f"{self.tag}_erinnerung", "channel": "Arzt", "timeout": 60, **self._klick()},
        )
