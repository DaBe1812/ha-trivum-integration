"""trivum Multiroom-Integration."""
from __future__ import annotations

import logging
import re

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TrivumApi, TrivumError
from .const import CONF_HOST, CONF_PORT, DEFAULT_PORT, DEFAULT_TITLE, DOMAIN, MANUFACTURER
from .coordinator import TrivumConfigEntry, TrivumCoordinator, TrivumFirmwareCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.MEDIA_PLAYER, Platform.UPDATE]

# Automatisch erzeugter Titel bis Version 2.1, z. B. "trivum (192.168.1.50) – 2 Zonen"
_OLD_AUTO_TITLE = re.compile(r"^trivum \(.+\) – \d+ Zonen$")


def _create_api(hass: HomeAssistant, entry: TrivumConfigEntry) -> TrivumApi:
    return TrivumApi(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data.get(CONF_PORT, DEFAULT_PORT),
    )


async def async_setup_entry(hass: HomeAssistant, entry: TrivumConfigEntry) -> bool:
    api = _create_api(hass, entry)
    coordinator = TrivumCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    try:
        firmware = await api.get_firmware_version()
    except TrivumError as err:
        _LOGGER.debug("Firmware-Version nicht abrufbar: %s", err)
        firmware = None

    # Gerät für den Server selbst; die Zonen hängen per via_device darunter
    serial = entry.unique_id
    hub = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, serial)},
        manufacturer=MANUFACTURER,
        model="Multiroom-Server",
        name=f"trivum {serial}",
        serial_number=serial,
        sw_version=firmware,
        configuration_url=api.base_url,
    )
    coordinator.hub_device_id = hub.id

    # Fehler hier blockieren das Setup nicht; die Update-Entität ist dann nur nicht verfügbar
    coordinator.firmware = TrivumFirmwareCoordinator(hass, entry, api)
    await coordinator.firmware.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TrivumConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: TrivumConfigEntry) -> bool:
    """Ältere Einträge auf das aktuelle Schema bringen."""
    if entry.version > 2:
        # Downgrade von einer neueren Version: nicht unterstützt
        return False

    if entry.version == 1:
        # v1 -> v2: Unique-IDs von host:port bzw. entry_id auf die Seriennummer umstellen
        try:
            serial = await _create_api(hass, entry).get_serial()
        except TrivumError as err:
            _LOGGER.error(
                "Migration nicht möglich, Seriennummer nicht abrufbar (%s). "
                "Server erreichbar machen und Integration neu laden",
                err,
            )
            return False

        other = hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, serial)
        if other is not None and other.entry_id != entry.entry_id:
            _LOGGER.error(
                "Migration nicht möglich: Der Server %s ist bereits als '%s' eingerichtet. "
                "Bitte einen der beiden Einträge löschen",
                serial,
                other.title,
            )
            return False

        old_prefix = f"{entry.entry_id}_"

        @callback
        def _migrate_entity(entity: er.RegistryEntry) -> dict[str, str] | None:
            if not entity.unique_id.startswith(old_prefix):
                return None
            return {"new_unique_id": f"{serial}_{entity.unique_id.removeprefix(old_prefix)}"}

        await er.async_migrate_entries(hass, entry.entry_id, _migrate_entity)

        dev_reg = dr.async_get(hass)
        for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
            identifiers = {
                (domain, f"{serial}_{ident.removeprefix(old_prefix)}")
                if domain == DOMAIN and ident.startswith(old_prefix)
                else (domain, ident)
                for domain, ident in device.identifiers
            }
            if identifiers != device.identifiers:
                dev_reg.async_update_device(device.id, new_identifiers=identifiers)

        hass.config_entries.async_update_entry(
            entry, unique_id=serial, version=2, minor_version=1
        )
        _LOGGER.info("trivum-Eintrag auf Version 2 migriert (Seriennummer %s)", serial)

    if entry.version == 2 and entry.minor_version < 2:
        # 2.1 -> 2.2: IP und Zonenzahl aus dem Titel nehmen; selbst vergebene Titel bleiben
        title = DEFAULT_TITLE if _OLD_AUTO_TITLE.match(entry.title) else entry.title
        hass.config_entries.async_update_entry(entry, title=title, minor_version=2)

    return True
