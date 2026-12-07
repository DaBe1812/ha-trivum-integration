"""update-Plattform: zeigt an, ob für den trivum-Server neue Firmware bereitsteht.

Installiert wird bewusst nicht aus Home Assistant heraus, sondern in der trivum-Weboberfläche.
"""
from __future__ import annotations

import re

from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityFeature,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import TrivumError
from .const import DOMAIN
from .coordinator import TrivumConfigEntry, TrivumFirmwareCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: TrivumConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    firmware = entry.runtime_data.firmware
    assert firmware is not None
    async_add_entities([TrivumFirmwareUpdate(firmware)])


def _version_key(version: str) -> tuple[int, ...]:
    """'11.01 build 1313' -> (11, 1, 1313) zum Vergleichen."""
    return tuple(int(part) for part in re.findall(r"\d+", version))


class TrivumFirmwareUpdate(CoordinatorEntity[TrivumFirmwareCoordinator], UpdateEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "firmware"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_entity_category = EntityCategory.CONFIG
    _attr_supported_features = UpdateEntityFeature.RELEASE_NOTES

    def __init__(self, coordinator: TrivumFirmwareCoordinator) -> None:
        super().__init__(coordinator)
        serial = coordinator.config_entry.unique_id
        self._attr_unique_id = f"{serial}_firmware"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, serial)})
        self._attr_release_url = f"{coordinator.api.base_url}/setup"

    @property
    def installed_version(self) -> str | None:
        return self.coordinator.data.get("installed") if self.coordinator.data else None

    @property
    def latest_version(self) -> str | None:
        return self.coordinator.data.get("latest") if self.coordinator.data else None

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        return _version_key(latest_version) > _version_key(installed_version)

    async def async_release_notes(self) -> str | None:
        """Änderungsliste aus der trivum-Oberfläche ("What's new") als Markdown."""
        try:
            heading, changes = await self.coordinator.api.get_release_notes()
        except TrivumError:
            return None
        if not changes:
            return None
        lines = [f"**{heading}**", ""] if heading else []
        for title, text in changes:
            # Mehrzeilige Texte als eingerückte Fortsetzung des Listenpunkts
            body = "\n  ".join(line.strip() for line in text.splitlines() if line.strip())
            lines.append(f"- **{title}:** {body}")
        return "\n".join(lines)
