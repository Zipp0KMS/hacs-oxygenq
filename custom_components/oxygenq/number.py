"""Zahlenfelder für Einstellungen (Vorwarnung, Losgehen)."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ArztConfigEntry
from .const import CONF_LOSGEHEN, CONF_VORWARNUNG
from .einstellung import einstellung_setzen
from .notifier import wert
from .sensor import geraet

ZAHLEN = {
    CONF_VORWARNUNG: "mdi:timer-sand",
    CONF_LOSGEHEN: "mdi:walk",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArztConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([Einstellzahl(entry, k, i) for k, i in ZAHLEN.items()])


class Einstellzahl(NumberEntity):
    """Minuten-Einstellung; 0 = aus."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False
    _attr_native_min_value = 0
    _attr_native_max_value = 240
    _attr_native_step = 5
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: ArztConfigEntry, key: str, icon: str) -> None:
        self._entry = entry
        self._key = key
        self._attr_translation_key = key
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = geraet(entry)

    @property
    def native_value(self) -> float:
        return float(wert(self._entry, self._key) or 0)

    async def async_set_native_value(self, value: float) -> None:
        einstellung_setzen(self.hass, self._entry, self._key, int(value))
        self.async_write_ha_state()
