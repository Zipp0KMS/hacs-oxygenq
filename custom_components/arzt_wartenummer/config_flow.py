"""Einrichtung und Einstellungen in der Oberfläche."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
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
    CONF_VORWARNUNG,
    CONF_ZONE,
    DEFAULTS,
    DOMAIN,
)

FARBEN = (CONF_FARBE_WARTEN, CONF_FARBE_STUNDE, CONF_FARBE_LOS, CONF_FARBE_NAECHSTER, CONF_FARBE_DRAN)


def _notify_dienste(hass: HomeAssistant) -> list[str]:
    dienste = sorted(hass.services.async_services_for_domain("notify"))
    mobil = [f"notify.{d}" for d in dienste if d.startswith("mobile_app_")]
    return mobil or [f"notify.{d}" for d in dienste if d not in ("send_message", "persistent_notification")]


def _minuten(maximum: int) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0, max=maximum, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
        )
    )


def _basis(hass: HomeAssistant, v: dict[str, Any]) -> dict:
    """Benachrichtigungsdienst und Praxis-Zone (Einrichtung und Optionen)."""
    dienste = _notify_dienste(hass)
    return {
        vol.Required(CONF_NOTIFY, default=v.get(CONF_NOTIFY) or (dienste[0] if dienste else vol.UNDEFINED)): selector.SelectSelector(
            selector.SelectSelectorConfig(options=dienste, custom_value=True, mode=selector.SelectSelectorMode.DROPDOWN)
        ),
        vol.Optional(CONF_ZONE, description={"suggested_value": v.get(CONF_ZONE)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="zone")
        ),
    }


def _einstellungen(v: dict[str, Any]) -> dict:
    def d(k: str) -> Any:
        return v.get(k, DEFAULTS[k])

    schema: dict = {
        vol.Required(CONF_VORWARNUNG, default=d(CONF_VORWARNUNG)): _minuten(240),
        vol.Required(CONF_LOSGEHEN, default=d(CONF_LOSGEHEN)): _minuten(240),
        vol.Required(CONF_PERSONEN_ERSATZ, default=d(CONF_PERSONEN_ERSATZ)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=50, step=1, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_LEISE, default=d(CONF_LEISE)): selector.BooleanSelector(),
        vol.Required(CONF_ERINNERUNG, default=d(CONF_ERINNERUNG)): selector.BooleanSelector(),
        vol.Required(CONF_ERINNERUNG_MIN, default=d(CONF_ERINNERUNG_MIN)): _minuten(60),
        vol.Required(CONF_AUFRAEUMEN_MIN, default=d(CONF_AUFRAEUMEN_MIN)): _minuten(240),
        vol.Required(CONF_TEILEN, default=d(CONF_TEILEN)): selector.BooleanSelector(),
        vol.Required(CONF_KANAL, default=d(CONF_KANAL)): selector.TextSelector(),
        vol.Optional(CONF_PFAD, description={"suggested_value": d(CONF_PFAD)}): selector.TextSelector(),
    }
    for f in FARBEN:
        schema[vol.Required(f, default=d(f))] = selector.TextSelector()
    return schema


def _pruefen(eingabe: dict[str, Any]) -> dict[str, str]:
    fehler: dict[str, str] = {}
    for f in FARBEN:
        w = str(eingabe.get(f, "")).strip()
        if w and not (len(w) == 7 and w.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in w[1:])):
            fehler[f] = "farbe"
    pfad = str(eingabe.get(CONF_PFAD) or "").strip()
    if pfad and not pfad.startswith("/"):
        fehler[CONF_PFAD] = "pfad"
    if not str(eingabe.get(CONF_NOTIFY, "notify.x")).startswith("notify."):
        fehler[CONF_NOTIFY] = "notify"
    return fehler


def _zahlen(eingabe: dict[str, Any]) -> dict[str, Any]:
    for k in (CONF_VORWARNUNG, CONF_LOSGEHEN, CONF_PERSONEN_ERSATZ, CONF_ERINNERUNG_MIN, CONF_AUFRAEUMEN_MIN):
        if k in eingabe:
            eingabe[k] = int(eingabe[k])
    eingabe.setdefault(CONF_PFAD, "")
    eingabe.setdefault(CONF_ZONE, "")
    return eingabe


class ArztConfigFlow(ConfigFlow, domain=DOMAIN):
    """Je Person ein Eintrag."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            fehler = _pruefen(user_input)
            st = self.hass.states.get(user_input[CONF_PERSON])
            if st and not st.attributes.get("user_id"):
                fehler[CONF_PERSON] = "kein_benutzer"
            if not fehler:
                await self.async_set_unique_id(user_input[CONF_PERSON])
                self._abort_if_unique_id_configured()
                name = st.name if st else user_input[CONF_PERSON]
                return self.async_create_entry(
                    title=f"Arzt-Wartenummer {name}",
                    data={k: user_input.get(k, "") for k in (CONF_PERSON, CONF_NOTIFY, CONF_ZONE)},
                    options=_zahlen({k: v for k, v in user_input.items() if k not in (CONF_PERSON, CONF_NOTIFY, CONF_ZONE)}),
                )

        v = user_input or {}
        schema = {
            vol.Required(CONF_PERSON, default=v.get(CONF_PERSON, vol.UNDEFINED)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="person")
            ),
            **_basis(self.hass, v),
            **_einstellungen(v),
        }
        return self.async_show_form(step_id="user", data_schema=vol.Schema(schema), errors=fehler)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return ArztOptionsFlow()


class ArztOptionsFlow(OptionsFlow):
    """Alles außer der Person ist im Nachgang änderbar."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            fehler = _pruefen(user_input)
            if not fehler:
                return self.async_create_entry(data=_zahlen(dict(user_input)))
        v = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        schema = {**_basis(self.hass, v), **_einstellungen(v)}
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema), errors=fehler)
