"""Tests für die Gruppenfunktionen der Zonen."""
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.trivum import const as c
from custom_components.trivum.api import TrivumConnectionError
from custom_components.trivum.const import CONF_HOST, CONF_PORT, DOMAIN

from .const import SERIAL, ZONE_DETAIL, ZONES

BASE = "custom_components.trivum.api.TrivumApi"
DATA = {CONF_HOST: "192.168.1.50", CONF_PORT: 80}
# Zwei Favoriten mit gleichem Namen: müssen unterscheidbar bleiben
SOURCES = {
    "Favorit": [("Radio", "f1"), ("Radio", "f2")],
    "Playlist": [("Party", "y1")],
}
KUCHE = "media_player.kuche"  # Zone 0
BAD = "media_player.bad"  # Zone 1


@pytest.fixture
def mock_api() -> Generator[dict[str, AsyncMock]]:
    with (
        patch(f"{BASE}.get_zones", new_callable=AsyncMock, return_value=ZONES),
        patch(f"{BASE}.get_zone", new_callable=AsyncMock, return_value=ZONE_DETAIL),
        patch(
            f"{BASE}.get_list",
            new_callable=AsyncMock,
            side_effect=lambda kind: SOURCES.get(kind, []),
        ),
        patch(f"{BASE}.get_firmware_version", new_callable=AsyncMock, return_value=None),
        patch(
            f"{BASE}.get_software_update",
            new_callable=AsyncMock,
            return_value={"installed": "1 build 1", "latest": "1 build 1"},
        ),
        patch(f"{BASE}.get_groups", new_callable=AsyncMock, return_value={}) as get_groups,
        patch(f"{BASE}.set_group", new_callable=AsyncMock) as set_group,
        patch(f"{BASE}.run_command", new_callable=AsyncMock) as run_command,
        patch(f"{BASE}.set_volume", new_callable=AsyncMock) as set_volume,
        patch(f"{BASE}.set_source", new_callable=AsyncMock) as set_source,
    ):
        yield {
            "get_groups": get_groups,
            "set_group": set_group,
            "run_command": run_command,
            "set_volume": set_volume,
            "set_source": set_source,
        }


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



# ---------- Zustand ----------
PLAYING = {
    "power": True,
    "volume": 16,
    "artist": "Test Artist",
    "album": "Test Album",
    "track": "Test Track",
    "image_url": "/cover/0.jpg",
    "stream_status": 5,
    "stream_length": 240,
    "stream_position": 42,
}


async def test_state_playing(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    with patch(f"{BASE}.get_zone", new_callable=AsyncMock, return_value=PLAYING):
        await _setup(hass)
    state = hass.states.get(KUCHE)
    assert state.state == "playing"
    assert state.attributes["volume_level"] == 0.16
    assert state.attributes["media_artist"] == "Test Artist"
    assert state.attributes["media_album_name"] == "Test Album"
    assert state.attributes["media_title"] == "Test Track"
    assert state.attributes["media_duration"] == 240
    assert state.attributes["media_position"] == 42
    assert state.attributes["entity_picture"]  # Cover über HA-Proxy
    entity = hass.data["entity_components"]["media_player"].get_entity(KUCHE)
    assert entity.media_image_url == "http://192.168.1.50:80/cover/0.jpg"


async def test_state_on_and_off(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """An, aber nichts läuft -> 'on'; ausgeschaltet -> 'off' (ZONE_DETAIL)."""
    with patch(
        f"{BASE}.get_zone",
        new_callable=AsyncMock,
        side_effect=lambda zone: {"power": True, "volume": 0} if zone == 0 else ZONE_DETAIL,
    ):
        await _setup(hass)
    assert hass.states.get(KUCHE).state == "on"
    assert hass.states.get(BAD).state == "off"
    assert "media_position" not in hass.states.get(KUCHE).attributes


async def test_source_list(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    await _setup(hass)
    assert hass.states.get(KUCHE).attributes["source_list"] == [
        "Line-In",
        "Tuner (UKW)",
        "Streaming",
        "Favorit: Radio",
        "Favorit: Radio (f2)",
        "Playlist: Party",
    ]


# ---------- Steuerung ----------
@pytest.mark.parametrize(
    ("service", "data", "command"),
    [
        ("turn_on", {}, c.CMD_POWER_ON),
        ("turn_off", {}, c.CMD_POWER_OFF),
        ("volume_up", {}, c.CMD_VOLUME_INC),
        ("volume_down", {}, c.CMD_VOLUME_DEC),
        ("media_next_track", {}, c.CMD_NEXT),
        ("media_previous_track", {}, c.CMD_PREV),
        ("media_play", {}, c.CMD_PLAY),
        ("media_pause", {}, c.CMD_PAUSE),
        ("media_stop", {}, c.CMD_STOP),
        ("select_source", {"source": "Line-In"}, c.CMD_DEFAULT_LINEIN),
    ],
)
async def test_commands(
    hass: HomeAssistant,
    mock_api: dict[str, AsyncMock],
    service: str,
    data: dict,
    command: int,
) -> None:
    await _setup(hass)
    await hass.services.async_call(
        "media_player", service, {"entity_id": BAD, **data}, blocking=True
    )
    mock_api["run_command"].assert_awaited_once_with(1, command)


async def test_volume_set(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    await _setup(hass)
    await hass.services.async_call(
        "media_player", "volume_set", {"entity_id": BAD, "volume_level": 0.42}, blocking=True
    )
    mock_api["set_volume"].assert_awaited_once_with(1, 42)


async def test_mute(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Der Mute-Status wird nach erfolgreichem Befehl angenommen (API liefert keinen)."""
    # HA zeigt Mute-Attribute nur bei eingeschaltetem Player (auch nach dem Refresh)
    with patch(
        f"{BASE}.get_zone", new_callable=AsyncMock, return_value={"power": True, "volume": 10}
    ):
        await _setup(hass)
        await hass.services.async_call(
            "media_player",
            "volume_mute",
            {"entity_id": BAD, "is_volume_muted": True},
            blocking=True,
        )
        mock_api["run_command"].assert_awaited_once_with(1, c.CMD_MUTE_ON)
        assert hass.states.get(BAD).attributes["is_volume_muted"] is True


async def test_mute_failed_keeps_state(
    hass: HomeAssistant, mock_api: dict[str, AsyncMock]
) -> None:
    with patch(
        f"{BASE}.get_zone", new_callable=AsyncMock, return_value={"power": True, "volume": 10}
    ):
        await _setup(hass)
        assert hass.states.get(BAD).state == "on"
        mock_api["run_command"].side_effect = TrivumConnectionError("down")
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                "media_player",
                "volume_mute",
                {"entity_id": BAD, "is_volume_muted": True},
                blocking=True,
            )
        # Auch nach der nächsten Abfrage: unbekannt geblieben statt fälschlich "stumm"
        await hass.config_entries.async_entries(DOMAIN)[0].runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(BAD).attributes.get("is_volume_muted") is None


async def test_select_favorite(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    await _setup(hass)
    await hass.services.async_call(
        "media_player",
        "select_source",
        {"entity_id": BAD, "source": "Favorit: Radio (f2)"},
        blocking=True,
    )
    mock_api["set_source"].assert_awaited_once_with(1, "f2")


async def test_select_unknown_source(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    await _setup(hass)
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            "media_player",
            "select_source",
            {"entity_id": BAD, "source": "Gibt es nicht"},
            blocking=True,
        )
    assert err.value.translation_key == "unknown_source"
    mock_api["set_source"].assert_not_awaited()


async def test_command_failed(hass: HomeAssistant, mock_api: dict[str, AsyncMock]) -> None:
    """Server nicht erreichbar -> verständliche, übersetzbare Fehlermeldung."""
    await _setup(hass)
    mock_api["run_command"].side_effect = TrivumConnectionError("down")
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            "media_player", "media_play", {"entity_id": BAD}, blocking=True
        )
    assert err.value.translation_key == "command_failed"
    assert err.value.translation_placeholders["zone"] == "Bad"
