"""Sensoren "Personen vor mir", "Wartezeit" und "Behandlungszimmer"."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import ArztConfigEntry
from .const import CONF_LOSGEHEN, CONF_PERSON, CONF_VORWARNUNG, DOMAIN, VERSION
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
    c = entry.runtime_data.coordinator
    async_add_entities([PersonenVorMir(c, entry), Wartezeit(c, entry), Behandlungszimmer(c, entry)])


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
            "warnung_1_min": wert(self._entry, CONF_VORWARNUNG),
            "warnung_2_min": wert(self._entry, CONF_LOSGEHEN),
            "system_id": self.coordinator.system_id,
            "praxis": (self._entry.runtime_data.notifier.ort() or {}).get("name"),
        }


class _Zusatz(CoordinatorEntity[ArztCoordinator], SensorEntity):
    """Gemeinsame Basis für Wartezeit und Behandlungszimmer."""

    _attr_has_entity_name = True
    _schluessel = ""

    def __init__(self, coordinator: ArztCoordinator, entry: ArztConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_translation_key = self._schluessel
        self._attr_unique_id = f"{entry.entry_id}_{self._schluessel}"
        self._attr_device_info = geraet(entry)

    @property
    def available(self) -> bool:
        return self.coordinator.link is None or super().available


class Wartezeit(_Zusatz):
    """Geschätzte Minuten bis zum Aufruf (0 = aufgerufen, leer = keine Schätzung)."""

    _schluessel = "wartezeit"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:timer-sand"

    @property
    def native_value(self) -> int | None:
        d = self.coordinator.data
        if not d:
            return None
        if d.get("state") == "called":
            return 0
        eta = d.get("eta_minutes")
        return None if eta is None else int(eta)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        d = self.coordinator.data or {}
        eta = d.get("eta_minutes")
        um = None
        if eta is not None and d.get("state") != "called":
            um = (dt_util.now() + timedelta(minutes=int(eta))).strftime("%H:%M")
        return {"dran_um": um, "minuten_pro_patient": d.get("minutes_per_patient")}


class Behandlungszimmer(_Zusatz):
    """Zimmer, in das man nach dem Aufruf gehen soll."""

    _schluessel = "behandlungszimmer"
    _attr_icon = "mdi:door-open"

    @property
    def native_value(self) -> str | None:
        d = self.coordinator.data
        if not d or d.get("state") != "called":
            return None
        return d.get("room") or None
