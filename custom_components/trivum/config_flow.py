"""Config Flow: IP/Hostname eingeben, Verbindung testen, später Adresse ändern."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TrivumApi, TrivumConnectionError, TrivumError
from .const import CONF_HOST, CONF_PORT, DEFAULT_PORT, DEFAULT_TITLE, DOMAIN


def _schema(host: str, port: int) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=host): str,
            vol.Required(CONF_PORT, default=port): int,
        }
    )


class TrivumConfigFlow(ConfigFlow, domain=DOMAIN):
    # Version 2: Unique-ID ist die Seriennummer des Servers (vorher host:port)
    VERSION = 2
    # Minor 2: Titel ohne IP und Zonenzahl
    MINOR_VERSION = 2

    async def _async_validate(
        self, user_input: dict[str, Any], errors: dict[str, str]
    ) -> tuple[dict[str, Any], str] | None:
        """Server unter der Adresse abfragen; liefert (Daten, Seriennummer) oder None bei Fehler."""
        data = {CONF_HOST: user_input[CONF_HOST].strip(), CONF_PORT: user_input[CONF_PORT]}
        api = TrivumApi(async_get_clientsession(self.hass), data[CONF_HOST], data[CONF_PORT])
        try:
            serial = await api.get_serial()
            await api.get_zones()
        except TrivumConnectionError:
            errors["base"] = "cannot_connect"
        except TrivumError:
            errors["base"] = "invalid_response"
        else:
            return data, serial
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None and (
            result := await self._async_validate(user_input, errors)
        ):
            data, serial = result
            await self.async_set_unique_id(serial)
            # Bekannter Server unter neuer Adresse: Adresse übernehmen statt Duplikat
            self._abort_if_unique_id_configured(updates=data)
            return self.async_create_entry(title=DEFAULT_TITLE, data=data)

        user_input = user_input or {}
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input.get(CONF_HOST, ""), user_input.get(CONF_PORT, DEFAULT_PORT)),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Host/Port eines bestehenden Eintrags ändern, z.B. nach IP-Wechsel."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None and (
            result := await self._async_validate(user_input, errors)
        ):
            data, serial = result
            await self.async_set_unique_id(serial)
            # Unter der neuen Adresse muss derselbe Server antworten
            self._abort_if_unique_id_mismatch(reason="wrong_server")
            return self.async_update_reload_and_abort(entry, data_updates=data)

        defaults = user_input or entry.data
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_schema(defaults[CONF_HOST], defaults.get(CONF_PORT, DEFAULT_PORT)),
            errors=errors,
        )
