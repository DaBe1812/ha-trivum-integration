"""Tests für den Config-Flow."""
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.trivum.api import TrivumConnectionError, TrivumError
from custom_components.trivum.const import CONF_HOST, CONF_PORT, DOMAIN

from .const import SERIAL, ZONES

USER_INPUT = {CONF_HOST: "192.168.1.50", CONF_PORT: 80}


@pytest.fixture
def mock_api():
    """Die Abfragen von TrivumApi im Config-Flow ersetzen."""
    with (
        patch(
            "custom_components.trivum.config_flow.TrivumApi.get_serial",
            new_callable=AsyncMock,
            return_value=SERIAL,
        ) as get_serial,
        patch(
            "custom_components.trivum.config_flow.TrivumApi.get_zones",
            new_callable=AsyncMock,
            return_value=ZONES,
        ),
    ):
        yield get_serial


@pytest.fixture
def mock_setup_entry():
    """Das echte Setup nach dem Anlegen des Eintrags verhindern."""
    with patch(
        "custom_components.trivum.async_setup_entry", return_value=True
    ) as mock:
        yield mock


async def test_user_flow(
    hass: HomeAssistant, mock_api: AsyncMock, mock_setup_entry: AsyncMock
) -> None:
    """Erfolgreiche Einrichtung über den UI-Dialog."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_HOST: " 192.168.1.50 "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == SERIAL
    assert result["title"] == "trivum"
    assert len(mock_setup_entry.mock_calls) == 1


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (TrivumConnectionError("down"), "cannot_connect"),
        (TrivumError("kaputt"), "invalid_response"),
    ],
)
async def test_user_flow_errors_and_recovery(
    hass: HomeAssistant,
    mock_api: AsyncMock,
    mock_setup_entry: AsyncMock,
    side_effect: Exception,
    error: str,
) -> None:
    """Fehler werden angezeigt, danach klappt ein zweiter Versuch."""
    mock_api.side_effect = side_effect
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    mock_api.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(mock_setup_entry.mock_calls) == 1


async def test_user_flow_already_configured_updates_host(
    hass: HomeAssistant, mock_api: AsyncMock, mock_setup_entry: AsyncMock
) -> None:
    """Derselbe Server wird nicht doppelt angelegt, eine neue Adresse wird übernommen."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        minor_version=2,
        unique_id=SERIAL,
        data={CONF_HOST: "192.168.1.99", CONF_PORT: 80},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data == USER_INPUT


@pytest.fixture
def config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Bestehender Eintrag mit alter Adresse."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        minor_version=2,
        unique_id=SERIAL,
        data={CONF_HOST: "192.168.1.99", CONF_PORT: 80},
    )
    entry.add_to_hass(hass)
    return entry


async def test_reconfigure_flow(
    hass: HomeAssistant,
    mock_api: AsyncMock,
    mock_setup_entry: AsyncMock,
    config_entry: MockConfigEntry,
) -> None:
    """Neue Adresse wird übernommen und der Eintrag neu geladen."""
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: " 192.168.1.50 ", CONF_PORT: 8080}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data == {CONF_HOST: "192.168.1.50", CONF_PORT: 8080}
    assert len(mock_setup_entry.mock_calls) == 1


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (TrivumConnectionError("down"), "cannot_connect"),
        (TrivumError("kaputt"), "invalid_response"),
    ],
)
async def test_reconfigure_flow_errors_and_recovery(
    hass: HomeAssistant,
    mock_api: AsyncMock,
    mock_setup_entry: AsyncMock,
    config_entry: MockConfigEntry,
    side_effect: Exception,
    error: str,
) -> None:
    """Fehler werden angezeigt, danach klappt ein zweiter Versuch."""
    mock_api.side_effect = side_effect
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    assert config_entry.data[CONF_HOST] == "192.168.1.99"

    mock_api.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data == USER_INPUT


async def test_reconfigure_flow_wrong_server(
    hass: HomeAssistant,
    mock_api: AsyncMock,
    mock_setup_entry: AsyncMock,
    config_entry: MockConfigEntry,
) -> None:
    """Antwortet unter der neuen Adresse ein anderer Server, bleibt alles beim Alten."""
    mock_api.return_value = "999999999"
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_server"
    assert config_entry.data[CONF_HOST] == "192.168.1.99"
