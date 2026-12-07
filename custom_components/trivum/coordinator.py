"""DataUpdateCoordinator für trivum."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TrivumApi, TrivumError
from .const import DOMAIN, FIRMWARE_SCAN_INTERVAL, LIST_PATHS, SCAN_INTERVAL_SECONDS

_LOGGER = logging.getLogger(__name__)

type TrivumConfigEntry = ConfigEntry[TrivumCoordinator]


class TrivumCoordinator(DataUpdateCoordinator[dict[int, dict[str, Any]]]):
    """Fragt alle Zonen zyklisch ab."""

    config_entry: TrivumConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TrivumConfigEntry, api: TrivumApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.api = api
        # source name -> short name for set.xml (z.B. "Favorit: Radio" -> "f1")
        self.sources: dict[str, str] = {}
        # Registry-ID des Server-Geräts, unter dem die Zonen hängen (gesetzt in async_setup_entry)
        self.hub_device_id: str | None = None
        # Firmware-Abfrage mit eigenem, langem Intervall (gesetzt in async_setup_entry)
        self.firmware: TrivumFirmwareCoordinator | None = None
        self._server_was_down = False

    async def _async_setup(self) -> None:
        """Einmalig: Quellenlisten laden."""
        for kind in LIST_PATHS:
            for name, short in await self.api.get_list(kind):
                key = f"{kind}: {name}"
                if key in self.sources:  # doppelte Namen unterscheidbar halten
                    key = f"{key} ({short})"
                self.sources[key] = short

    async def _async_update_data(self) -> dict[int, dict[str, Any]]:
        try:
            zones = await self.api.get_zones()
            details = await asyncio.gather(*(self.api.get_zone(z["id"]) for z in zones))
            groups = await self.api.get_groups()
        except TrivumError as err:
            self._server_was_down = True
            raise UpdateFailed(str(err)) from err

        if self._server_was_down:
            # Server war weg und ist zurück, z.B. nach einem Firmware-Update mit Neustart:
            # Firmware sofort neu abfragen statt auf das nächste Intervall zu warten
            self._server_was_down = False
            if self.firmware is not None:
                await self.firmware.async_request_refresh()

        result: dict[int, dict[str, Any]] = {}
        for zone, detail in zip(zones, details, strict=True):
            result[zone["id"]] = {**zone, **detail, "group_master": groups.get(zone["id"])}
        return result


class TrivumFirmwareCoordinator(DataUpdateCoordinator[dict[str, str]]):
    """Fragt selten ab, ob für den Server ein Firmware-Update bereitsteht."""

    config_entry: TrivumConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: TrivumConfigEntry,
        api: TrivumApi,
        hub_device_id: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_firmware",
            update_interval=FIRMWARE_SCAN_INTERVAL,
        )
        self.api = api
        self._hub_device_id = hub_device_id

    async def _async_update_data(self) -> dict[str, str]:
        await self._async_update_hub_firmware()
        try:
            return await self.api.get_software_update()
        except TrivumError as err:
            raise UpdateFailed(str(err)) from err

    async def _async_update_hub_firmware(self) -> None:
        """Firmware-Angabe am Server-Gerät aktuell halten (aus getStatus.xml)."""
        try:
            firmware = await self.api.get_firmware_version()
        except TrivumError as err:
            _LOGGER.debug("Firmware-Version nicht abrufbar: %s", err)
            return
        dev_reg = dr.async_get(self.hass)
        device = dev_reg.async_get(self._hub_device_id)
        if firmware and device is not None and device.sw_version != firmware:
            dev_reg.async_update_device(self._hub_device_id, sw_version=firmware)
