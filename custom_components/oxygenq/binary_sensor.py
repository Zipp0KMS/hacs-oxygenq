"""Binärsensor "In der Praxis" (eigener Geofence um die gewählte Praxis)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import ArztConfigEntry
from .sensor import geraet


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArztConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([InDerPraxis(entry)])


class InDerPraxis(BinarySensorEntity):
    """An, wenn die Person im Radius der Praxis ist."""

    _attr_has_entity_name = True
    _attr_translation_key = "in_der_praxis"
    _attr_device_class = BinarySensorDeviceClass.PRESENCE
    _attr_should_poll = False

    def __init__(self, entry: ArztConfigEntry) -> None:
        self._entry = entry
        self._n = entry.runtime_data.notifier
        self._attr_unique_id = f"{entry.entry_id}_in_der_praxis"
        self._attr_device_info = geraet(entry)

    async def async_added_to_hass(self) -> None:
        @callback
        def neu(*_: Any) -> None:
            self.async_write_ha_state()

        self.async_on_remove(async_dispatcher_connect(self.hass, self._n.signal, neu))
        self.async_on_remove(async_track_state_change_event(self.hass, self._n.tracker(), neu))
        self.async_on_remove(self._n.c.async_add_listener(neu))

    @property
    def available(self) -> bool:
        return self._n.ort() is not None

    @property
    def is_on(self) -> bool | None:
        return self._n._in_zone() if self._n.ort() else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        o = self._n.ort() or {}
        a = self._n.abstand()
        return {
            "praxis": o.get("name"),
            "latitude": o.get("latitude"),
            "longitude": o.get("longitude"),
            "radius": o.get("radius"),
            "abstand_m": round(a) if a is not None else None,
        }
