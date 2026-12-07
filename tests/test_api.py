"""Tests für das Auslesen der trivum-Antworten (mit echten, gekürzten Serverantworten)."""
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from custom_components.trivum.api import TrivumApi, TrivumError

FIXTURES = Path(__file__).parent / "fixtures"


def _api_returning(text: str) -> TrivumApi:
    api = TrivumApi(session=None, host="192.168.1.50")  # type: ignore[arg-type]
    api._get = AsyncMock(return_value=text)  # type: ignore[method-assign]
    return api


async def test_software_update_available() -> None:
    api = _api_returning((FIXTURES / "software_update.xml").read_text())
    assert await api.get_software_update() == {
        "installed": "11.01 build 1261",
        "latest": "11.01 build 1313",
    }


async def test_software_update_up_to_date() -> None:
    api = _api_returning(
        "<rows><row><type>action</type>"
        "<help>Installed_3A v11.01 (Build 1313)_3Cbr_3E_26nbsp;</help></row></rows>"
    )
    assert await api.get_software_update() == {
        "installed": "11.01 build 1313",
        "latest": "11.01 build 1313",
    }


async def test_software_update_without_versions() -> None:
    """Ohne Sitzung/Visu-ID antwortet der Server mit 'No keypad for connection'."""
    api = _api_returning(
        "<rows><row><type>action</type>"
        "<text>getMenu(softwareUpdate)_3A_20No_20keypad_20for_20connection</text></row></rows>"
    )
    with pytest.raises(TrivumError):
        await api.get_software_update()


async def test_release_notes() -> None:
    api = _api_returning((FIXTURES / "release_notes.xml").read_text())
    heading, changes = await api.get_release_notes()
    assert heading == "Update from V11.01 build 1261 to V11.01 build 1313"
    assert changes == [
        (
            "Change from 2.12.2026",
            "Änderung: System: Verbesserte Protokollierungsoptionen für die Audiowiedergabe.",
        ),
        (
            "Fix from 25.11.2026",
            "Fehlerbehebung: System: Manchmal war ein Airplay- oder SpotifyConnect-Eingang\n"
            "erst nach einem Neustart sichtbar.",
        ),
    ]


async def test_firmware_version() -> None:
    api = _api_returning(
        '<rows><userdata name="version">trivum V11.01 Beta build 1261 Oct  9 2026 11:25:25 '
        "TC:bbb OS:linux</userdata></rows>"
    )
    assert await api.get_firmware_version() == "V11.01 Beta build 1261"


async def test_serial() -> None:
    api = _api_returning("<rows><head><snr>101009968</snr></head></rows>")
    assert await api.get_serial() == "101009968"
    api = _api_returning("<rows><head></head></rows>")
    with pytest.raises(TrivumError):
        await api.get_serial()


async def test_groups() -> None:
    """Zone -> Hauptzone; 255 (keine Gruppe) fällt weg."""
    api = _api_returning((FIXTURES / "selection_grouped.xml").read_text())
    assert await api.get_groups() == {0: 0, 1: 0}


@pytest.mark.parametrize(
    ("zone", "master", "members", "query"),
    [
        (1, 0, {0, 1}, "zone=1&oldgroup=0&members=++"),  # Küche zum Bad dazu
        (1, 0, {0}, "zone=1&oldgroup=0&members=+-"),  # Küche wieder heraus
        (3, 0, {0, 3}, "zone=3&oldgroup=0&members=+--+"),
    ],
)
async def test_set_group(zone: int, master: int, members: set[int], query: str) -> None:
    api = _api_returning("<rows/>")
    await api.set_group(zone, master, members)
    api._get.assert_awaited_once_with(f"/xml/zone/createGroup.xml?{query}")


async def test_zone_status_numeric() -> None:
    """Ab Firmware-Build 1313 liefert getAll.xml den Status als 1/0."""
    api = _api_returning(
        "<rows><zone><id>0</id><description>Bad</description><status>1</status>"
        "<volume>15</volume></zone><zone><id>1</id><description>K_FCche</description>"
        "<status>0</status><volume>15</volume></zone></rows>"
    )
    zones = await api.get_zones()
    assert [(z["id"], z["power"]) for z in zones] == [(0, True), (1, False)]
