"""Tests für Setup und Migration."""
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.trivum.api import TrivumConnectionError
from custom_components.trivum.const import CONF_HOST, CONF_PORT, DOMAIN

from .const import SERIAL, ZONE_DETAIL, ZONES

DATA = {CONF_HOST: "192.168.1.50", CONF_PORT: 80}


@pytest.fixture
def mock_api() -> Generator[AsyncMock]:
    """Alle Abfragen von TrivumApi ersetzen; liefert den get_serial-Mock."""
    base = "custom_components.trivum.api.TrivumApi"
    with (
        patch(f"{base}.get_serial", new_callable=AsyncMock, return_value=SERIAL) as serial,
        patch(f"{base}.get_zones", new_callable=AsyncMock, return_value=ZONES),
        patch(f"{base}.get_zone", new_callable=AsyncMock, return_value=ZONE_DETAIL),
        patch(f"{base}.get_list", new_callable=AsyncMock, return_value=[]),
    ):
        yield serial


async def test_setup_and_unload(hass: HomeAssistant, mock_api: AsyncMock) -> None:
    """Setup legt eine Entität pro Zone mit Seriennummer in der Unique-ID an."""
    entry = MockConfigEntry(domain=DOMAIN, version=2, minor_version=2, unique_id=SERIAL, data=DATA)
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    ent_reg = er.async_get(hass)
    unique_ids = {e.unique_id for e in er.async_entries_for_config_entry(ent_reg, entry.entry_id)}
    assert unique_ids == {f"{SERIAL}_0", f"{SERIAL}_1"}

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


def _v1_entry(hass: HomeAssistant) -> tuple[MockConfigEntry, er.RegistryEntry, dr.DeviceEntry]:
    """Eintrag im alten Schema mit einer bereits registrierten Entität und Gerät."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        title="trivum (192.168.1.50) – 2 Zonen",
        unique_id="192.168.1.50:80",
        data=DATA,
    )
    entry.add_to_hass(hass)
    old_id = f"{entry.entry_id}_0"
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, old_id)}, name="Küche"
    )
    entity = er.async_get(hass).async_get_or_create(
        "media_player",
        DOMAIN,
        old_id,
        config_entry=entry,
        device_id=device.id,
        suggested_object_id="kuche_alt",
    )
    return entry, entity, device


async def test_migrate_v1_to_v2(hass: HomeAssistant, mock_api: AsyncMock) -> None:
    """Unique-IDs von Eintrag, Entitäten und Geräten wechseln auf die Seriennummer."""
    entry, entity, device = _v1_entry(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (2, 2)
    assert entry.unique_id == SERIAL
    assert entry.title == "trivum"

    migrated = er.async_get(hass).async_get(entity.entity_id)
    assert migrated is not None
    assert migrated.unique_id == f"{SERIAL}_0"
    assert migrated.entity_id == "media_player.kuche_alt"  # Entity-ID bleibt erhalten

    migrated_device = dr.async_get(hass).async_get(device.id)
    assert migrated_device is not None
    assert migrated_device.identifiers == {(DOMAIN, f"{SERIAL}_0")}


async def test_migrate_server_unreachable(hass: HomeAssistant, mock_api: AsyncMock) -> None:
    """Ohne Seriennummer bleibt der Eintrag unverändert auf Version 1."""
    mock_api.side_effect = TrivumConnectionError("down")
    entry, entity, _ = _v1_entry(hass)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert entry.version == 1
    assert er.async_get(hass).async_get(entity.entity_id).unique_id == f"{entry.entry_id}_0"


async def test_migrate_duplicate_server(hass: HomeAssistant, mock_api: AsyncMock) -> None:
    """Ist der Server schon unter seiner Seriennummer eingerichtet, wird nicht migriert."""
    MockConfigEntry(domain=DOMAIN, version=2, minor_version=2, unique_id=SERIAL, data=DATA).add_to_hass(hass)
    entry, _, _ = _v1_entry(hass)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert entry.unique_id == "192.168.1.50:80"


async def test_migrate_from_future_version(hass: HomeAssistant) -> None:
    """Einträge einer neueren Version werden nicht angefasst."""
    entry = MockConfigEntry(domain=DOMAIN, version=3, unique_id=SERIAL, data=DATA)
    entry.add_to_hass(hass)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR


@pytest.mark.parametrize(
    ("old_title", "new_title"),
    [
        ("trivum (192.168.1.50) – 2 Zonen", "trivum"),
        ("Musik Erdgeschoss", "Musik Erdgeschoss"),  # selbst vergeben: bleibt
    ],
)
async def test_migrate_title(
    hass: HomeAssistant, mock_api: AsyncMock, old_title: str, new_title: str
) -> None:
    """2.1 -> 2.2 entfernt IP und Zonenzahl nur aus automatisch erzeugten Titeln."""
    entry = MockConfigEntry(
        domain=DOMAIN, version=2, minor_version=1, title=old_title, unique_id=SERIAL, data=DATA
    )
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.minor_version == 2
    assert entry.title == new_title
    mock_api.assert_not_called()  # kein Serverzugriff für die Titel-Migration nötig
