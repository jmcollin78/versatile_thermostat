# pylint: disable=protected-access, unused-argument, line-too-long
"""Reproduction of #2296: a Sonoff TRVZB in its own Auto mode is reported as heat_cool by ZHA,
although it lists only off and heat. A VTherm following its underlying must not adopt this mode,
which the VTherm does not offer."""

import pytest
from homeassistant.components.climate import HVACAction
from homeassistant.core import HomeAssistant

from custom_components.versatile_thermostat.const import (
    CENTRAL_MODE_HEAT_ONLY,
    CONF_AUTO_REGULATION_MODE,
    CONF_AUTO_REGULATION_VALVE,
    CONF_CLOSING_DEGREE_LIST,
    CONF_OPENING_DEGREE_LIST,
    CONF_PROP_FUNCTION,
    CONF_TPI_COEF_EXT,
    CONF_TPI_COEF_INT,
    PROPORTIONAL_FUNCTION_TPI,
)
from custom_components.versatile_thermostat.thermostat_climate_valve import ThermostatOverClimateValve
from custom_components.versatile_thermostat.vtherm_hvac_mode import VThermHvacMode_HEAT, VThermHvacMode_OFF
from .commons import (
    DOMAIN,
    MockConfigEntry,
    PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    create_and_register_mock_climate,
    create_and_register_mock_number,
    create_thermostat,
)


@pytest.mark.parametrize("central_mode", [None, CENTRAL_MODE_HEAT_ONLY])
async def test_unsupported_underlying_hvac_mode_is_not_adopted(hass: HomeAssistant, skip_hass_states_is_state, skip_turn_on_off_heater, skip_send_event, central_mode):
    """The TRVZB goes heat -> heat_cool (its Auto mode) -> heat, with the setpoint of its own schedule.

    With the central mode "heat only", the effective mode stays heat while the requested mode is heat_cool,
    as in the logs of the issue. Before the fix, the return to heat then left the requested mode on heat_cool."""
    await create_and_register_mock_climate(
        hass, "mock_climate", "MockClimateName", {}, hvac_mode=VThermHvacMode_HEAT, hvac_action=HVACAction.OFF, hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_HEAT]
    )
    await create_and_register_mock_number(hass, "mock_opening", "MockOpening", value=0, min=0, max=100)
    await create_and_register_mock_number(hass, "mock_closing", "MockClosing", value=100, min=0, max=100)
    config = PARTIAL_CLIMATE_NOT_REGULATED_CONFIG | {
        CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
        CONF_OPENING_DEGREE_LIST: ["number.mock_opening"],
        CONF_CLOSING_DEGREE_LIST: ["number.mock_closing"],
        CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
        CONF_TPI_COEF_INT: 0.3,
        CONF_TPI_COEF_EXT: 0.1,
    }
    entry = MockConfigEntry(domain=DOMAIN, title="TheOverClimateMockName", unique_id="valve2296", data=config)
    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    try:
        assert isinstance(entity, ThermostatOverClimateValve)
        assert entity.hvac_modes == ["heat", "sleep", "off"]
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        entity.set_follow_underlying_temp_change(True)
        await hass.async_block_till_done()
        under = entity.underlying_entity(0)
        entity._last_central_mode = central_mode
        assert entity.vtherm_hvac_mode == VThermHvacMode_HEAT

        # The button of the TRVZB switches it to its Auto mode: heat_cool, without setpoint.
        hass.states.async_set(under.entity_id, "heat_cool", {"hvac_action": HVACAction.OFF})
        await hass.async_block_till_done()
        assert entity.requested_state.hvac_mode == VThermHvacMode_HEAT
        assert entity.vtherm_hvac_mode == VThermHvacMode_HEAT

        # A second press brings the TRVZB back to heat, with the setpoint of its schedule.
        hass.states.async_set(under.entity_id, "heat", {"hvac_action": HVACAction.OFF, "temperature": 19.0})
        await hass.async_block_till_done()
        assert entity.requested_state.hvac_mode == VThermHvacMode_HEAT
        assert entity.vtherm_hvac_mode == VThermHvacMode_HEAT

        # A mode the VTherm offers is still followed.
        hass.states.async_set(under.entity_id, "off", {"hvac_action": HVACAction.OFF, "temperature": 19.0})
        await hass.async_block_till_done()
        assert entity.requested_state.hvac_mode == VThermHvacMode_OFF
    finally:
        entity.remove_thermostat()
