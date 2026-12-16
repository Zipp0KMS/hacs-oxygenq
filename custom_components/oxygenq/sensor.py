"""Sensor "Personen vor mir"."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ArztConfigEntry
from .const import CONF_LOSGEHEN, CONF_PERSON, DOMAIN, VERSION
from .coordinator import ArztCoordinator
from .notifier import user_id_von, wert


def geraet(entry: ArztConfigEntry) -> DeviceInfo:
    """Gemeinsames Gerät je Person."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Oxygen.Q",
        model="Warteschlange",
        sw_version=VERSION,
        entry_type=DeviceEntryType.SERVICE,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArztConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([PersonenVorMir(entry.runtime_data.coordinator, entry)])


class PersonenVorMir(CoordinatorEntity[ArztCoordinator], SensorEntity):
    """Wie viele Personen sind noch vor mir?"""

    _attr_has_entity_name = True
    _attr_translation_key = "personen_vor_mir"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:doctor"

    def __init__(self, coordinator: ArztCoordinator, entry: ArztConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_personen_vor_mir"
        self._attr_device_info = geraet(entry)

    @property
    def available(self) -> bool:
        # Ohne aktive Nummer verfügbar (Wert leer), bei Abfragefehler nicht verfügbar
        return self.coordinator.link is None or super().available

    @property
    def native_value(self) -> int | None:
        d = self.coordinator.data
        return d.get("ahead") if d else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data or {}
        person = wert(self._entry, CONF_PERSON)
        return {
            "integration": DOMAIN,
            "config_entry_id": self._entry.entry_id,
            "person": person,
            "user_id": user_id_von(self.hass, person),
            "link": self.coordinator.link,
            "state": d.get("state") if d else "no_ticket",
            "ticket": d.get("ticket"),
            "zone": d.get("zone"),
            "last_call": d.get("last_call"),
            "last_call_time": d.get("last_call_time"),
            "last_call_room": d.get("last_call_room"),
            "room": d.get("room"),
            "minutes_per_patient": d.get("minutes_per_patient"),
            "eta_minutes": d.get("eta_minutes"),
            "losgehen_min": wert(self._entry, CONF_LOSGEHEN),
            "system_id": self.coordinator.system_id,
            "praxis": (self._entry.runtime_data.notifier.ort() or {}).get("name"),
        }
