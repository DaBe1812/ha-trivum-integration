"""Tests für die Firmware-Update-Entität."""
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.trivum.api import TrivumConnectionError
from custom_components.trivum.const import CONF_HOST, CONF_PORT, DOMAIN

from .const import SERIAL, ZONE_DETAIL, ZONES

BASE = "custom_components.trivum.api.TrivumApi"
DATA = {CONF_HOST: "192.168.1.50", CONF_PORT: 80}


@pytest.fixture
def mock_api() -> Generator[dict[str, AsyncMock]]:
    """Alle Abfragen ersetzen; liefert die Mocks für Firmware und Release-Notes."""
    with (
        patch(f"{BASE}.get_zones", new_callable=AsyncMock, return_value=ZONES),
        patch(f"{BASE}.get_zone", new_callable=AsyncMock, return_value=ZONE_DETAIL),
        patch(f"{BASE}.get_list", new_callable=AsyncMock, return_value=[]),
        patch(f"{BASE}.get_groups", new_callable=AsyncMock, return_value={}),
        patch(f"{BASE}.get_firmware_version", new_callable=AsyncMock, return_value=None),
        patch(
            f"{BASE}.get_software_update",
            new_callable=AsyncMock,
            return_value={"installed": "11.01 build 1261", "latest": "11.01 build 1313"},
        ) as software_update,
        patch(
            f"{BASE}.get_release_notes",
            new_callable=AsyncMock,
            return_value=(
                "Update from V11.01 build 1261 to V11.01 build 1313",
                [
                    ("Change from 2.12.2026", "Änderung: System: Bessere Protokolle."),
                    ("Fix from 26.10.2026", "Behoben: Airplay: Verbindung.\nJetzt automatisch."),
                ],
            ),
        ) as release_notes,
    ):
        yield {"software_update": software_update, "release_notes": release_notes}


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, version=2, minor_version=2, unique_id=SERIAL, data=DATA)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _entity_id(hass: HomeAssistant) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("update", DOMAIN, f"{SERIAL}_firmware")
    assert entity_id is not None
    return entity_id


async def test_update_available(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Neuere Firmware -> Update-Entität ist 'on' und hängt am Server-Gerät."""
    entry = await _setup(hass)
    entity_id = _entity_id(hass)

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == STATE_ON
    assert state.attributes["installed_version"] == "11.01 build 1261"
    assert state.attributes["latest_version"] == "11.01 build 1313"
    assert state.attributes["release_url"] == "http://192.168.1.50:80/setup"

    entity = er.async_get(hass).async_get(entity_id)
    hub = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SERIAL), entry.entry_id)
    assert entity.device_id == hub.id


async def test_up_to_date(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Gleiche Version -> 'off'."""
    mock_api["software_update"].return_value = {
        "installed": "11.01 build 1313",
        "latest": "11.01 build 1313",
    }
    await _setup(hass)
    assert hass.states.get(_entity_id(hass)).state == STATE_OFF


async def test_build_compared_numerically(
    hass: HomeAssistant, mock_api: dict[str, AsyncMock]
) -> None:
    """Build 999 ist älter als Build 1261, obwohl es als Text größer ist."""
    mock_api["software_update"].return_value = {
        "installed": "11.01 build 1261",
        "latest": "11.01 build 999",
    }
    await _setup(hass)
    assert hass.states.get(_entity_id(hass)).state == STATE_OFF


async def test_firmware_unavailable(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Fehlschlagende Firmware-Abfrage blockiert das Setup nicht."""
    mock_api["software_update"].side_effect = TrivumConnectionError("down")
    await _setup(hass)
    assert hass.states.get(_entity_id(hass)).state == STATE_UNAVAILABLE


async def test_release_notes(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_api: dict[str, AsyncMock],
) -> None:
    """Release-Notes kommen als Markdown-Liste."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "update/release_notes", "entity_id": _entity_id(hass)})
    result = await client.receive_json()

    assert result["success"]
    assert result["result"] == (
        "**Update from V11.01 build 1261 to V11.01 build 1313**\n"
        "\n"
        "- **Change from 2.12.2026:** Änderung: System: Bessere Protokolle.\n"
        "- **Fix from 26.10.2026:** Behoben: Airplay: Verbindung.\n"
        "  Jetzt automatisch."
    )


async def test_release_notes_unavailable(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_api: dict[str, AsyncMock],
) -> None:
    """Sind die Release-Notes nicht abrufbar, gibt es keine statt eines Fehlers."""
    mock_api["release_notes"].side_effect = TrivumConnectionError("down")
    await _setup(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "update/release_notes", "entity_id": _entity_id(hass)})
    result = await client.receive_json()

    assert result["success"]
    assert result["result"] is None


async def test_firmware_refresh_after_server_restart(
    hass: HomeAssistant, mock_api: dict[str, AsyncMock]
) -> None:
    """Nach einem Firmware-Update startet der Server neu; danach sofort neu abfragen."""
    with (
        patch(f"{BASE}.get_firmware_version", new_callable=AsyncMock) as firmware_version,
        patch(f"{BASE}.get_zones", new_callable=AsyncMock, return_value=ZONES) as get_zones,
    ):
        firmware_version.return_value = "V11.01 Beta build 1261"
        entry = await _setup(hass)
        entity_id = _entity_id(hass)
        dev_reg = dr.async_get(hass)
        hub = dev_reg.async_get_device_by_identifier((DOMAIN, SERIAL), entry.entry_id)
        assert hub.sw_version == "V11.01 Beta build 1261"
        assert hass.states.get(entity_id).state == STATE_ON

        coordinator = entry.runtime_data

        # Server ist während des Updates weg ...
        get_zones.side_effect = TrivumConnectionError("down")
        await coordinator.async_refresh()
        assert not coordinator.last_update_success

        # ... und kommt mit neuer Firmware zurück
        get_zones.side_effect = None
        firmware_version.return_value = "V11.01 Latest build 1313"
        mock_api["software_update"].return_value = {
            "installed": "11.01 build 1313",
            "latest": "11.01 build 1313",
        }
        firmware = coordinator.firmware
        with patch.object(
            firmware, "async_request_refresh", new_callable=AsyncMock
        ) as request_refresh:
            await coordinator.async_refresh()
            request_refresh.assert_awaited_once()  # nach der Rückkehr angestoßen ...
            await coordinator.async_refresh()
            request_refresh.assert_awaited_once()  # ... aber nur einmal, nicht bei jeder Abfrage

        # Die angestoßene (sonst entprellte) Abfrage hier direkt ausführen
        await firmware.async_refresh()
        await hass.async_block_till_done()

    assert hass.states.get(entity_id).state == STATE_OFF
    hub = dev_reg.async_get_device_by_identifier((DOMAIN, SERIAL), entry.entry_id)
    assert hub.sw_version == "V11.01 Latest build 1313"
