"""Einrichtung und Einstellungen in der Oberfläche."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_ADRESSE,
    CONF_AUFRAEUMEN_MIN,
    CONF_ERINNERUNG,
    CONF_ERINNERUNG_MIN,
    CONF_FARBE_DRAN,
    CONF_FARBE_LOS,
    CONF_FARBE_NAECHSTER,
    CONF_FARBE_STUNDE,
    CONF_FARBE_WARTEN,
    CONF_KANAL,
    CONF_LAT,
    CONF_LEISE,
    CONF_LON,
    CONF_LOSGEHEN,
    CONF_NOTIFY,
    CONF_ORT,
    CONF_PERSON,
    CONF_PERSONEN_ERSATZ,
    CONF_PFAD,
    CONF_PRAXIS_ID,
    CONF_PRAXIS_MODUS,
    CONF_PRAXIS_NAME,
    CONF_RADIUS,
    CONF_TEILEN,
    CONF_VORWARNUNG,
    CONF_ZONE,
    DEFAULTS,
    DOMAIN,
    MODUS_ADRESSE,
    MODUS_AUTO,
    MODUS_KARTE,
    MODUS_LISTE,
    MODUS_ZONE,
    NAME,
    RADIUS_STANDARD,
)
from .praxen import Praxisverzeichnis, adresse_suchen

FARBEN = (CONF_FARBE_WARTEN, CONF_FARBE_STUNDE, CONF_FARBE_LOS, CONF_FARBE_NAECHSTER, CONF_FARBE_DRAN)
FELD_PRAXIS = "praxis"
PRAXIS_SCHLUESSEL = (
    CONF_PRAXIS_MODUS, CONF_PRAXIS_ID, CONF_PRAXIS_NAME, CONF_ADRESSE,
    CONF_ZONE, CONF_LAT, CONF_LON, CONF_RADIUS,
)


async def _verzeichnis(hass: HomeAssistant) -> Praxisverzeichnis:
    verz = hass.data.get(DOMAIN)
    if not isinstance(verz, Praxisverzeichnis):
        verz = Praxisverzeichnis(hass)
        await verz.async_laden()
    return verz


def _notify_dienste(hass: HomeAssistant) -> list[str]:
    dienste = sorted(hass.services.async_services_for_domain("notify"))
    mobil = [f"notify.{d}" for d in dienste if d.startswith("mobile_app_")]
    return mobil or [f"notify.{d}" for d in dienste if d not in ("send_message", "persistent_notification")]


def _zahl(maximum: int, einheit: str | None = "min", schritt: int = 1) -> selector.NumberSelector:
    konfig = selector.NumberSelectorConfig(min=0, max=maximum, step=schritt, mode=selector.NumberSelectorMode.BOX)
    if einheit:
        konfig["unit_of_measurement"] = einheit
    return selector.NumberSelector(konfig)


def _einstellungen(hass: HomeAssistant, v: dict[str, Any]) -> dict:
    def d(k: str) -> Any:
        return v.get(k, DEFAULTS[k])

    dienste = _notify_dienste(hass)
    schema: dict = {
        vol.Required(CONF_NOTIFY, default=v.get(CONF_NOTIFY) or (dienste[0] if dienste else vol.UNDEFINED)): selector.SelectSelector(
            selector.SelectSelectorConfig(options=dienste, custom_value=True, mode=selector.SelectSelectorMode.DROPDOWN)
        ),
        vol.Required(CONF_VORWARNUNG, default=d(CONF_VORWARNUNG)): _zahl(240),
        vol.Required(CONF_LOSGEHEN, default=d(CONF_LOSGEHEN)): _zahl(240),
        vol.Required(CONF_PERSONEN_ERSATZ, default=d(CONF_PERSONEN_ERSATZ)): _zahl(50, None),
        vol.Required(CONF_LEISE, default=d(CONF_LEISE)): selector.BooleanSelector(),
        vol.Required(CONF_ERINNERUNG, default=d(CONF_ERINNERUNG)): selector.BooleanSelector(),
        vol.Required(CONF_ERINNERUNG_MIN, default=d(CONF_ERINNERUNG_MIN)): _zahl(60),
        vol.Required(CONF_AUFRAEUMEN_MIN, default=d(CONF_AUFRAEUMEN_MIN)): _zahl(240),
        vol.Required(CONF_TEILEN, default=d(CONF_TEILEN)): selector.BooleanSelector(),
        vol.Required(CONF_KANAL, default=d(CONF_KANAL)): selector.TextSelector(),
        vol.Optional(CONF_PFAD, description={"suggested_value": d(CONF_PFAD)}): selector.TextSelector(),
    }
    for f in FARBEN:
        schema[vol.Required(f, default=d(f))] = selector.TextSelector()
    return schema


def _einstellungen_pruefen(eingabe: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    fehler: dict[str, str] = {}
    for f in FARBEN:
        w = str(eingabe.get(f, "")).strip()
        if w and not (len(w) == 7 and w.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in w[1:])):
            fehler[f] = "farbe"
    pfad = str(eingabe.get(CONF_PFAD) or "").strip()
    if pfad and not pfad.startswith("/"):
        fehler[CONF_PFAD] = "pfad"
    if not str(eingabe.get(CONF_NOTIFY, "")).startswith("notify."):
        fehler[CONF_NOTIFY] = "notify"
    for k in (CONF_VORWARNUNG, CONF_LOSGEHEN, CONF_PERSONEN_ERSATZ, CONF_ERINNERUNG_MIN, CONF_AUFRAEUMEN_MIN):
        if k in eingabe:
            eingabe[k] = int(eingabe[k])
    eingabe[CONF_PFAD] = pfad
    return eingabe, fehler


class PraxisSchritte:
    """Gemeinsame Schritte "Praxis wählen" für Einrichtung und Optionen."""

    hass: HomeAssistant
    _werte: dict[str, Any]
    _vorschlag: dict[str, Any]

    async def _nach_praxis(self) -> ConfigFlowResult:  # pragma: no cover - überschrieben
        raise NotImplementedError

    async def async_step_praxis(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        verz = await _verzeichnis(self.hass)
        if user_input is not None:
            wahl = user_input[FELD_PRAXIS]
            for k in PRAXIS_SCHLUESSEL:
                self._werte.pop(k, None)
            self._werte[CONF_RADIUS] = int(user_input.get(CONF_RADIUS) or 0)
            if wahl.startswith("liste:"):
                self._werte[CONF_PRAXIS_MODUS] = MODUS_LISTE
                self._werte[CONF_PRAXIS_ID] = wahl.split(":", 1)[1]
                return await self._nach_praxis()
            self._werte[CONF_PRAXIS_MODUS] = wahl
            if wahl == MODUS_ZONE:
                return await self.async_step_zone()
            if wahl == MODUS_ADRESSE:
                return await self.async_step_adresse()
            if wahl == MODUS_KARTE:
                self._vorschlag = {}
                return await self.async_step_karte()
            return await self._nach_praxis()

        optionen = [
            selector.SelectOptionDict(value=f"liste:{p['id']}", label=f"{p['name']} – {p.get('adresse', '')}")
            for p in verz.liste
        ]
        optionen += [
            selector.SelectOptionDict(value=MODUS_AUTO, label="Automatisch aus der Wartenummer erkennen (unbekannte Praxis wird gelernt)"),
            selector.SelectOptionDict(value=MODUS_ZONE, label="Vorhandene Home-Assistant-Zone"),
            selector.SelectOptionDict(value=MODUS_ADRESSE, label="Adresse eingeben"),
            selector.SelectOptionDict(value=MODUS_KARTE, label="Punkt auf der Karte wählen"),
        ]
        alt = self._werte.get(CONF_PRAXIS_MODUS)
        vorgabe = f"liste:{self._werte.get(CONF_PRAXIS_ID)}" if alt == MODUS_LISTE else (alt or MODUS_AUTO)
        schema = vol.Schema(
            {
                vol.Required(FELD_PRAXIS, default=vorgabe): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=optionen, mode=selector.SelectSelectorMode.LIST)
                ),
                vol.Required(CONF_RADIUS, default=int(self._werte.get(CONF_RADIUS) or 0)): _zahl(5000, "m", 10),
            }
        )
        return self.async_show_form(step_id="praxis", data_schema=schema)  # type: ignore[attr-defined]

    async def async_step_zone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None and user_input.get(CONF_ZONE):
            self._werte[CONF_ZONE] = user_input[CONF_ZONE]
            return await self._nach_praxis()
        schema = vol.Schema(
            {vol.Required(CONF_ZONE): selector.EntitySelector(selector.EntitySelectorConfig(domain="zone"))}
        )
        return self.async_show_form(step_id="zone", data_schema=schema)  # type: ignore[attr-defined]

    async def async_step_adresse(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            treffer = await adresse_suchen(self.hass, user_input[CONF_ADRESSE])
            if treffer:
                self._werte[CONF_ADRESSE] = user_input[CONF_ADRESSE]
                self._werte[CONF_PRAXIS_NAME] = user_input.get(CONF_PRAXIS_NAME) or ""
                self._vorschlag = treffer
                return await self.async_step_karte()
            fehler[CONF_ADRESSE] = "nicht_gefunden"
        v = user_input or {}
        schema = vol.Schema(
            {
                vol.Optional(CONF_PRAXIS_NAME, description={"suggested_value": v.get(CONF_PRAXIS_NAME)}): selector.TextSelector(),
                vol.Required(CONF_ADRESSE, default=v.get(CONF_ADRESSE, vol.UNDEFINED)): selector.TextSelector(),
            }
        )
        return self.async_show_form(step_id="adresse", data_schema=schema, errors=fehler)  # type: ignore[attr-defined]

    async def async_step_karte(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None and user_input.get(CONF_ORT):
            ort = user_input[CONF_ORT]
            self._werte[CONF_LAT] = round(float(ort["latitude"]), 7)
            self._werte[CONF_LON] = round(float(ort["longitude"]), 7)
            if ort.get("radius"):
                self._werte[CONF_RADIUS] = int(round(float(ort["radius"])))
            if CONF_PRAXIS_NAME in user_input:
                self._werte[CONF_PRAXIS_NAME] = user_input[CONF_PRAXIS_NAME] or ""
            return await self._nach_praxis()

        lat = self._vorschlag.get("latitude", self._werte.get(CONF_LAT, self.hass.config.latitude))
        lon = self._vorschlag.get("longitude", self._werte.get(CONF_LON, self.hass.config.longitude))
        radius = int(self._werte.get(CONF_RADIUS) or RADIUS_STANDARD)
        schema = vol.Schema(
            {
                vol.Optional(CONF_PRAXIS_NAME, description={"suggested_value": self._werte.get(CONF_PRAXIS_NAME)}): selector.TextSelector(),
                vol.Required(CONF_ORT, default={"latitude": lat, "longitude": lon, "radius": radius}): selector.LocationSelector(
                    selector.LocationSelectorConfig(radius=True, icon="mdi:doctor")
                ),
            }
        )
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="karte",
            data_schema=schema,
            description_placeholders={"gefunden": self._vorschlag.get("anzeige", "–")},
        )


class OxygenqConfigFlow(PraxisSchritte, ConfigFlow, domain=DOMAIN):
    """Je Person ein Eintrag."""

    VERSION = 1

    def __init__(self) -> None:
        self._werte: dict[str, Any] = {}
        self._vorschlag: dict[str, Any] = {}
        self._person: str | None = None
        self._titel = NAME

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            st = self.hass.states.get(user_input[CONF_PERSON])
            if st and not st.attributes.get("user_id"):
                fehler[CONF_PERSON] = "kein_benutzer"
            else:
                await self.async_set_unique_id(user_input[CONF_PERSON])
                self._abort_if_unique_id_configured()
                self._person = user_input[CONF_PERSON]
                self._titel = f"Oxygen.Q {st.name if st else self._person}"
                return await self.async_step_praxis()
        schema = vol.Schema(
            {vol.Required(CONF_PERSON): selector.EntitySelector(selector.EntitySelectorConfig(domain="person"))}
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=fehler)

    async def _nach_praxis(self) -> ConfigFlowResult:
        return await self.async_step_einstellungen()

    async def async_step_einstellungen(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            eingabe, fehler = _einstellungen_pruefen(dict(user_input))
            if not fehler:
                return self.async_create_entry(
                    title=self._titel,
                    data={CONF_PERSON: self._person},
                    options={**self._werte, **eingabe},
                )
        schema = vol.Schema(_einstellungen(self.hass, user_input or {}))
        return self.async_show_form(step_id="einstellungen", data_schema=schema, errors=fehler)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return OxygenqOptionsFlow()


class OxygenqOptionsFlow(PraxisSchritte, OptionsFlow):
    """Praxis und Einstellungen im Nachgang ändern."""

    def __init__(self) -> None:
        self._werte: dict[str, Any] = {}
        self._vorschlag: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._werte = dict(self.config_entry.options)
        return self.async_show_menu(step_id="init", menu_options=["praxis", "einstellungen"])

    async def _nach_praxis(self) -> ConfigFlowResult:
        await self._gelernte_praxis_merken()
        return self.async_create_entry(data=self._werte)

    async def _gelernte_praxis_merken(self) -> None:
        """Adresse für eine erkannte, unbekannte Praxis sofort für alle merken."""
        if self._werte.get(CONF_PRAXIS_MODUS) not in (MODUS_ADRESSE, MODUS_KARTE, MODUS_LISTE, MODUS_ZONE):
            return
        daten = getattr(self.config_entry, "runtime_data", None)
        system_id = daten.coordinator.system_id if daten else None
        verz = await _verzeichnis(self.hass)
        if not system_id or verz.nach_system(system_id):
            return
        if self._werte[CONF_PRAXIS_MODUS] == MODUS_LISTE:
            p = verz.nach_id(self._werte.get(CONF_PRAXIS_ID))
        elif self._werte[CONF_PRAXIS_MODUS] == MODUS_ZONE:
            z = self.hass.states.get(self._werte.get(CONF_ZONE, ""))
            p = {"name": z.name, **{k: z.attributes.get(k) for k in ("latitude", "longitude", "radius")}} if z else None
        else:
            p = {
                "name": self._werte.get(CONF_PRAXIS_NAME) or self._werte.get(CONF_ADRESSE) or "Praxis",
                "adresse": self._werte.get(CONF_ADRESSE),
                "latitude": self._werte.get(CONF_LAT),
                "longitude": self._werte.get(CONF_LON),
                "radius": self._werte.get(CONF_RADIUS) or RADIUS_STANDARD,
            }
        if p and p.get("latitude") is not None:
            await verz.async_lernen(system_id, p)
            await self.hass.services.async_call(
                "persistent_notification", "dismiss", {"notification_id": f"{DOMAIN}_neue_praxis_{system_id}"}
            )

    async def async_step_einstellungen(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            eingabe, fehler = _einstellungen_pruefen(dict(user_input))
            if not fehler:
                return self.async_create_entry(data={**self._werte, **eingabe})
        v = {**self._werte, **(user_input or {})}
        schema = vol.Schema(_einstellungen(self.hass, v))
        return self.async_show_form(step_id="einstellungen", data_schema=schema, errors=fehler)
