"""Einstellungen aus Entitäten (Schalter/Zahl) ändern – ohne die Integration neu zu laden."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

_OHNE_NEULADEN: set[str] = set()


def einstellung_setzen(hass: HomeAssistant, entry: ConfigEntry, key: str, value: Any) -> None:
    """Option speichern; der Notifier liest Optionen bei jeder Nutzung neu."""
    _OHNE_NEULADEN.add(entry.entry_id)
    if not hass.config_entries.async_update_entry(entry, options={**entry.options, key: value}):
        _OHNE_NEULADEN.discard(entry.entry_id)


def neuladen_ueberspringen(entry: ConfigEntry) -> bool:
    """True, wenn die letzte Änderung von einer Entität kam (einmalig)."""
    if entry.entry_id in _OHNE_NEULADEN:
        _OHNE_NEULADEN.discard(entry.entry_id)
        return True
    return False
