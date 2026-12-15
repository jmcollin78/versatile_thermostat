"""Verify the optional auto-fan plugin against the real thermostat runtime."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.core import HomeAssistant

from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import


async def test_external_auto_fan_controls_underlying(hass: HomeAssistant, fake_temp_sensor):
    """A plugin manager can publish its state and send a fan command through the runtime."""
    factory_module = pytest.importorskip("custom_components.vtherm_auto_fan_extended.factory")
    registry = pytest.importorskip("custom_components.vtherm_auto_fan_extended.registry")
    await create_and_register_mock_climate(
        hass, "mock_climate", "MockClimateName", fan_modes=["low", "high", "auto"]
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: fake_temp_sensor.entity_id,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        },
    )
    thermostat = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    factory = factory_module.AutoFanManagerFactory()
    api.register_feature_manager(factory)
    try:
        await hass.async_block_till_done()
        manager = thermostat.get_feature_manager(factory.name)
        assert manager is not None
        assert thermostat.underlying_fan_modes == ["low", "high", "auto"]

        await thermostat.async_set_hvac_mode(VThermHvacMode_HEAT)
        await thermostat.async_set_temperature(temperature=24)
        await send_temperature_change_event(thermostat, 18, datetime.now(get_tz(hass)))

        bucket = registry.entity_bucket(hass, thermostat.unique_id)
        bucket["switch"] = MagicMock(is_on=True)
        bucket["numbers"] = {
            "low": MagicMock(native_value=1.0),
            "high": MagicMock(native_value=2.0),
        }
        with patch.object(thermostat.underlying_entity(0), "set_fan_mode", new_callable=AsyncMock) as send:
            await thermostat.async_control_heating(force=True)
        send.assert_awaited_once_with("high")
        thermostat.update_custom_attributes()
        assert thermostat.extra_state_attributes["auto_fan"]["selected_fan_mode"] == "high"
        assert "auto_fan_mode" not in thermostat.extra_state_attributes["vtherm_over_climate"]
    finally:
        api.unregister_feature_manager(factory.name)
