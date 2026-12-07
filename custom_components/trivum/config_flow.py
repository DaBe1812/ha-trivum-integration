"""Config Flow: IP/Hostname eingeben, Verbindung testen."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TrivumApi, TrivumConnectionError, TrivumError
from .const import CONF_HOST, CONF_PORT, DEFAULT_PORT, DEFAULT_TITLE, DOMAIN


class TrivumConfigFlow(ConfigFlow, domain=DOMAIN):
    # Version 2: Unique-ID ist die Seriennummer des Servers (vorher host:port)
    VERSION = 2
    # Minor 2: Titel ohne IP und Zonenzahl
    MINOR_VERSION = 2

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            api = TrivumApi(async_get_clientsession(self.hass), host, port)
            try:
                serial = await api.get_serial()
                await api.get_zones()
            except TrivumConnectionError:
                errors["base"] = "cannot_connect"
            except TrivumError:
                errors["base"] = "invalid_response"
            else:
                await self.async_set_unique_id(serial)
                # Bekannter Server unter neuer Adresse: Adresse übernehmen statt Duplikat
                self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})
                return self.async_create_entry(
                    title=DEFAULT_TITLE,
                    data={CONF_HOST: host, CONF_PORT: port},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=(user_input or {}).get(CONF_PORT, DEFAULT_PORT)): int,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
