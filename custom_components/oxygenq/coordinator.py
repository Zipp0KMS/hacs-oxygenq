"""Coordinator: fragt die Wartenummer ab, solange ein Link aktiv ist."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import OxygenFehler, TicketNichtGefunden, abfragen, ticket_id_aus
from .const import DOMAIN, LOGGER, SCAN_NORMAL, SCAN_SCHNELL


class ArztCoordinator(DataUpdateCoordinator[dict[str, Any] | None]):
    """Hält den aktiven Link und die letzten Daten."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=None,
            config_entry=entry,
        )
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.link: str | None = None
        self.system_id: str | None = None

    async def async_laden(self) -> None:
        """Gespeicherten Link nach Neustart laden."""
        gespeichert = await self._store.async_load() or {}
        self.link = gespeichert.get("link") or None
        self.system_id = gespeichert.get("system_id") or None
        if self.link:
            self.update_interval = timedelta(seconds=SCAN_NORMAL)

    async def _speichern(self) -> None:
        await self._store.async_save({"link": self.link, "system_id": self.system_id})

    async def _async_update_data(self) -> dict[str, Any] | None:
        ticket_id = ticket_id_aus(self.link)
        if not ticket_id:
            self.update_interval = None
            return None
        try:
            daten = await abfragen(async_get_clientsession(self.hass), ticket_id)
        except TicketNichtGefunden:
            LOGGER.warning("Wartenummer %s nicht gefunden – wird beendet", ticket_id)
            self.link = None
            self.update_interval = None
            await self._speichern()
            return None
        except OxygenFehler as err:
            raise UpdateFailed(f"Oxygen.queue nicht erreichbar: {err}") from err

        ahead = daten.get("ahead")
        schnell = daten.get("state") != "called" and ahead is not None and ahead <= 1
        self.update_interval = timedelta(seconds=SCAN_SCHNELL if schnell else SCAN_NORMAL)
        daten["link"] = self.link
        if daten.get("system_id") and daten["system_id"] != self.system_id:
            self.system_id = daten["system_id"]
            await self._speichern()
        return daten

    async def async_uebernehmen(self, url: str) -> None:
        """Neue Wartenummer setzen und sofort abfragen."""
        self.link = url.strip()
        self.update_interval = timedelta(seconds=SCAN_NORMAL)
        await self._speichern()
        await self.async_refresh()

    async def async_beenden(self) -> None:
        """Wartenummer beenden, Abfrage stoppen."""
        self.link = None
        self.update_interval = None
        await self._speichern()
        self.async_set_updated_data(None)
