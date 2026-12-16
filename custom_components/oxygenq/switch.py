"""Schalter für Einstellungen (Erinnerung, Teilen, Leise in der Praxis)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ArztConfigEntry
from .const import CONF_ERINNERUNG, CONF_LEISE, CONF_TEILEN
from .einstellung import einstellung_setzen
from .notifier import wert
from .sensor import geraet

SCHALTER = {
    CONF_ERINNERUNG: "mdi:bell-ring-outline",
    CONF_TEILEN: "mdi:share-variant-outline",
    CONF_LEISE: "mdi:volume-off",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArztConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([Einstellschalter(entry, k, i) for k, i in SCHALTER.items()])


class Einstellschalter(SwitchEntity):
    """Schaltet eine Option des Eintrags."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, entry: ArztConfigEntry, key: str, icon: str) -> None:
        self._entry = entry
        self._key = key
        self._attr_translation_key = key
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = geraet(entry)

    @property
    def is_on(self) -> bool:
        return bool(wert(self._entry, self._key))

    async def async_turn_on(self, **kwargs: Any) -> None:
        einstellung_setzen(self.hass, self._entry, self._key, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        einstellung_setzen(self.hass, self._entry, self._key, False)
        self.async_write_ha_state()
