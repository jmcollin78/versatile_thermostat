# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument

"""Tests the availability of the log collector across the VTherm lifecycle."""

from unittest.mock import patch

import pytest

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import MockConfigEntry

from vtherm_api.log_collector import get_vtherm_logger

from custom_components.versatile_thermostat.const import (
    CONF_NAME,
    DOMAIN,
    SERVICE_DOWNLOAD_LOGS,
)

from .commons import FULL_SWITCH_CONFIG, create_thermostat, search_entity

ENTITY_ID = "climate.theoverswitchmockname"


async def _setup_only_thermostat(hass: HomeAssistant, fake_underlying_switch) -> tuple[MockConfigEntry, str]:
    """Set up the only VTherm of the instance, without any plugin registration."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        data={**FULL_SWITCH_CONFIG, CONF_NAME: "TheOverSwitchMockName"},
    )
    thermostat = await create_thermostat(hass, entry, ENTITY_ID)
    assert thermostat
    return entry, ENTITY_ID


async def test_last_entry_reload_keeps_the_log_collector(hass: HomeAssistant, fake_underlying_switch):
    """Reloading the only VTherm keeps the collector and the records already buffered."""
    entry, _ = await _setup_only_thermostat(hass, fake_underlying_switch)
    handler = hass.data[DOMAIN]["log_handler"]
    assert handler is not None

    get_vtherm_logger(f"{DOMAIN}.lifecycle_test").warning("TheOverSwitchMockName - before reload")
    buffered = handler.size
    assert buffered > 0

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert search_entity(hass, ENTITY_ID, "climate") is not None
    # The same collector is re-attached: the records of the reload are kept.
    assert hass.data[DOMAIN]["log_handler"] is handler
    assert handler.size >= buffered


async def test_download_logs_works_after_last_entry_reload(hass: HomeAssistant, fake_underlying_switch):
    """The download_logs service exports with the collector of the reloaded VTherm."""
    entry, entity_id = await _setup_only_thermostat(hass, fake_underlying_switch)
    handler = hass.data[DOMAIN]["log_handler"]

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    with patch("vtherm_api.log_collector.async_export_logs") as mock_export:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_DOWNLOAD_LOGS,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )

    mock_export.assert_awaited_once()
    assert mock_export.call_args.kwargs["handler"] is handler


async def test_download_logs_raises_when_the_log_collector_is_missing(hass: HomeAssistant, fake_underlying_switch):
    """A missing collector fails the service call instead of silently doing nothing."""
    _, entity_id = await _setup_only_thermostat(hass, fake_underlying_switch)
    hass.data[DOMAIN].pop("log_handler")

    with pytest.raises(HomeAssistantError, match="Log collector is not initialized"):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_DOWNLOAD_LOGS,
            {ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
