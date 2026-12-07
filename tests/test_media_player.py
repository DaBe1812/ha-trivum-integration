"""Tests für die Gruppenfunktionen der Zonen."""
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.trivum.const import CONF_HOST, CONF_PORT, DOMAIN

from .const import SERIAL, ZONE_DETAIL, ZONES

BASE = "custom_components.trivum.api.TrivumApi"
DATA = {CONF_HOST: "192.168.1.50", CONF_PORT: 80}
KUCHE = "media_player.kuche"  # Zone 0
BAD = "media_player.bad"  # Zone 1


@pytest.fixture
def mock_api() -> Generator[dict[str, AsyncMock]]:
    with (
        patch(f"{BASE}.get_zones", new_callable=AsyncMock, return_value=ZONES),
        patch(f"{BASE}.get_zone", new_callable=AsyncMock, return_value=ZONE_DETAIL),
        patch(f"{BASE}.get_list", new_callable=AsyncMock, return_value=[]),
        patch(f"{BASE}.get_firmware_version", new_callable=AsyncMock, return_value=None),
        patch(
            f"{BASE}.get_software_update",
            new_callable=AsyncMock,
            return_value={"installed": "1 build 1", "latest": "1 build 1"},
        ),
        patch(f"{BASE}.get_groups", new_callable=AsyncMock, return_value={}) as get_groups,
        patch(f"{BASE}.set_group", new_callable=AsyncMock) as set_group,
    ):
        yield {"get_groups": get_groups, "set_group": set_group}


async def _setup(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, version=2, minor_version=2, unique_id=SERIAL, data=DATA)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_group_members(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Gruppierte Zonen zeigen ihre Gruppe, Hauptzone zuerst."""
    mock_api["get_groups"].return_value = {0: 1, 1: 1}  # Bad (1) ist Hauptzone
    await _setup(hass)
    # Beim Start kennt die erste Zone die zweite Entität noch nicht; die nächste Abfrage
    # (im Betrieb nach spätestens 5 s) gleicht das aus
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    for entity_id in (KUCHE, BAD):
        state = hass.states.get(entity_id)
        assert state.attributes["group_members"] == [BAD, KUCHE]
        assert state.attributes["supported_features"] & MediaPlayerEntityFeature.GROUPING


async def test_not_grouped(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    await _setup(hass)
    assert hass.states.get(KUCHE).attributes["group_members"] == []


async def test_join(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Bad zur Küche holen: createGroup von Zone 1 mit Hauptzone 0."""
    await _setup(hass)
    await hass.services.async_call(
        "media_player", "join", {"entity_id": KUCHE, "group_members": [BAD]}, blocking=True
    )
    mock_api["set_group"].assert_awaited_once_with(1, 0, {0, 1})


async def test_join_into_existing_group(
    hass: HomeAssistant, mock_api: dict[str, AsyncMock]
) -> None:
    """Join auf einem Gruppenmitglied nutzt dessen Hauptzone; vorhandene Mitglieder bleiben."""
    mock_api["get_groups"].return_value = {0: 1, 1: 1}
    await _setup(hass)
    await hass.services.async_call(
        "media_player", "join", {"entity_id": KUCHE, "group_members": [BAD]}, blocking=True
    )
    mock_api["set_group"].assert_not_awaited()  # Bad ist schon drin


async def test_join_foreign_entity(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Fremde Player (z.B. von Music Assistant) lassen sich nicht in eine trivum-Gruppe holen."""
    await _setup(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "media_player",
            "join",
            {"entity_id": KUCHE, "group_members": ["media_player.fremd"]},
            blocking=True,
        )
    mock_api["set_group"].assert_not_awaited()


async def test_unjoin_member(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Ein Mitglied verlässt die Gruppe, die Hauptzone bleibt."""
    mock_api["get_groups"].return_value = {0: 0, 1: 0}
    await _setup(hass)
    await hass.services.async_call("media_player", "unjoin", {"entity_id": BAD}, blocking=True)
    mock_api["set_group"].assert_awaited_once_with(1, 0, {0})


async def test_unjoin_master_dissolves(
    hass: HomeAssistant, mock_api: dict[str, AsyncMock]
) -> None:
    """Unjoin auf der Hauptzone löst die übrigen Zonen heraus, die Hauptzone spielt weiter."""
    mock_api["get_groups"].return_value = {0: 0, 1: 0}
    await _setup(hass)
    await hass.services.async_call("media_player", "unjoin", {"entity_id": KUCHE}, blocking=True)
    mock_api["set_group"].assert_awaited_once_with(1, 0, {0})


async def test_unjoin_not_grouped(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    await _setup(hass)
    await hass.services.async_call("media_player", "unjoin", {"entity_id": KUCHE}, blocking=True)
    mock_api["set_group"].assert_not_awaited()
