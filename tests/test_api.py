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
