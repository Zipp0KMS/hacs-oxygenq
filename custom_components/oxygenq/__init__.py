"""Oxygen.Q Warteschlange für Home Assistant."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import voluptuous as vol

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_ENTRY_ID,
    ATTR_URL,
    ATTR_USER_ID,
    CARD_URL,
    CONF_PERSON,
    DOMAIN,
    RE_TICKET,
    SERVICE_BEENDEN,
    SERVICE_UEBERNEHMEN,
    VERSION,
)
from .coordinator import ArztCoordinator
from .notifier import ArztNotifier, user_id_von, wert
from .praxen import Praxisverzeichnis

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass
class ArztDaten:
    coordinator: ArztCoordinator
    notifier: ArztNotifier


type ArztConfigEntry = ConfigEntry[ArztDaten]

ZIEL = {
    vol.Optional(ATTR_ENTRY_ID): cv.string,
    vol.Optional(ATTR_USER_ID): cv.string,
    vol.Optional(ATTR_ENTITY_ID): cv.entity_ids,
}
SCHEMA_UEBERNEHMEN = vol.Schema({vol.Required(ATTR_URL): cv.string, **ZIEL})
SCHEMA_BEENDEN = vol.Schema(ZIEL)


def _eintrag(hass: HomeAssistant, call: ServiceCall, user_fallback: bool = True) -> ArztConfigEntry:
    """Welcher Eintrag ist gemeint? entry_id > Entität > user_id > Aufrufer > einziger Eintrag."""
    eintraege: list[ArztConfigEntry] = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
    ]
    if not eintraege:
        raise ServiceValidationError("Oxygen.Q Warteschlange ist nicht eingerichtet.")

    if eid := call.data.get(ATTR_ENTRY_ID):
        for e in eintraege:
            if e.entry_id == eid:
                return e
    if entities := call.data.get(ATTR_ENTITY_ID):
        reg = er.async_get(hass)
        for ent in entities:
            if (r := reg.async_get(ent)) and r.config_entry_id:
                for e in eintraege:
                    if e.entry_id == r.config_entry_id:
                        return e
    uid = call.data.get(ATTR_USER_ID) or (call.context.user_id if user_fallback else None)
    if uid:
        for e in eintraege:
            if user_id_von(hass, wert(e, CONF_PERSON)) == uid:
                return e
    if len(eintraege) == 1:
        return eintraege[0]
    raise ServiceValidationError(
        "Mehrere Personen eingerichtet – bitte config_entry_id, entity_id oder user_id angeben."
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Praxisliste laden, Karte bereitstellen und Dienste anmelden (einmalig)."""
    verz = Praxisverzeichnis(hass)
    await verz.async_laden()
    hass.data[DOMAIN] = verz
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                CARD_URL,
                str(Path(__file__).parent / "frontend" / "oxygenq-card.js"),
                cache_headers=False,
            )
        ]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")

    async def uebernehmen(call: ServiceCall) -> None:
        url = call.data[ATTR_URL]
        m = RE_TICKET.search(url)
        if not m:
            raise ServiceValidationError("Das ist kein Oxygen.queue-Link (…oxygenq.com/t/…).")
        e = _eintrag(hass, call)
        await e.runtime_data.coordinator.async_uebernehmen(m.group(0))

    async def beenden(call: ServiceCall) -> None:
        e = _eintrag(hass, call)
        await e.runtime_data.coordinator.async_beenden()

    hass.services.async_register(DOMAIN, SERVICE_UEBERNEHMEN, uebernehmen, schema=SCHEMA_UEBERNEHMEN)
    hass.services.async_register(DOMAIN, SERVICE_BEENDEN, beenden, schema=SCHEMA_BEENDEN)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ArztConfigEntry) -> bool:
    coordinator = ArztCoordinator(hass, entry)
    await coordinator.async_laden()
    if coordinator.link:
        await coordinator.async_refresh()
    notifier = ArztNotifier(hass, entry, coordinator, hass.data[DOMAIN])
    entry.runtime_data = ArztDaten(coordinator, notifier)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    notifier.starten()
    entry.async_on_unload(notifier.stoppen)
    entry.async_on_unload(entry.add_update_listener(_neu_laden))
    return True


async def _neu_laden(hass: HomeAssistant, entry: ArztConfigEntry) -> None:
    """Geänderte Einstellungen sofort übernehmen."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ArztConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
