"""Praxisverzeichnis: mitgelieferte Liste + aus Tickets gelernte Praxen."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .const import DOMAIN, LOGGER, NOMINATIM_URL, VERSION


class Praxisverzeichnis:
    """Kennt Praxen mit Lage; gelernte Praxen gelten für alle Personen."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.liste: list[dict[str, Any]] = []
        self.gelernt: dict[str, dict[str, Any]] = {}
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.praxen")

    async def async_laden(self) -> None:
        pfad = Path(__file__).parent / "praxen.json"

        def lesen() -> list[dict[str, Any]]:
            return json.loads(pfad.read_text(encoding="utf-8"))

        try:
            self.liste = await self.hass.async_add_executor_job(lesen)
        except (OSError, ValueError) as err:
            LOGGER.error("praxen.json nicht lesbar: %s", err)
            self.liste = []
        self.gelernt = (await self._store.async_load() or {}).get("praxen", {})

    def nach_id(self, praxis_id: str | None) -> dict[str, Any] | None:
        return next((p for p in self.liste if p["id"] == praxis_id), None)

    def nach_system(self, system_id: str | None) -> dict[str, Any] | None:
        if not system_id:
            return None
        if system_id in self.gelernt:
            return self.gelernt[system_id]
        return next((p for p in self.liste if p.get("system_id") == system_id), None)

    async def async_lernen(self, system_id: str, praxis: dict[str, Any]) -> None:
        """Lage einer Praxis zu ihrer Oxygen-System-ID merken."""
        if not system_id:
            return
        eintrag = {
            k: praxis.get(k)
            for k in ("id", "name", "adresse", "latitude", "longitude", "radius")
            if praxis.get(k) is not None
        }
        eintrag["system_id"] = system_id
        if self.gelernt.get(system_id) == eintrag:
            return
        self.gelernt[system_id] = eintrag
        await self._store.async_save({"praxen": self.gelernt})
        LOGGER.info("Praxis für System %s gemerkt: %s", system_id, eintrag.get("name"))


async def adresse_suchen(hass: HomeAssistant, adresse: str) -> dict[str, Any] | None:
    """Adresse über OpenStreetMap (Nominatim) in Koordinaten umwandeln."""
    session = async_get_clientsession(hass)
    try:
        async with session.get(
            NOMINATIM_URL,
            params={"q": adresse, "format": "jsonv2", "limit": 1, "addressdetails": 0},
            headers={
                "User-Agent": f"HomeAssistant-oxygenq/{VERSION} (github.com/Zipp0KMS/hacs-oxygenq)",
                "Accept-Language": "de",
            },
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status != 200:
                return None
            daten = await resp.json()
    except (aiohttp.ClientError, TimeoutError, ValueError):
        return None
    if not daten:
        return None
    t = daten[0]
    return {
        "latitude": float(t["lat"]),
        "longitude": float(t["lon"]),
        "anzeige": t.get("display_name", adresse),
    }
