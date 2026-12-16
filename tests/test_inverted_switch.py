# pylint: disable=unused-argument, line-too-long, protected-access
"""Test of the inverted switch option: the physical switch is the opposite of the heater command."""
import logging

from homeassistant.core import HomeAssistant

from custom_components.versatile_thermostat.thermostat_switch import (
    ThermostatOverSwitch,
)
from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .test_inhibition import advance

logging.getLogger().setLevel(logging.DEBUG)

SWITCH = "switch.mock_switch"

TEMPS = {"eco": 17, "comfort": 18, "boost": 21}


def inverted_switch_entry() -> MockConfigEntry:
    """An over_switch TPI thermostat whose switch is physically inverted"""
    data = {
        CONF_NAME: "TheOverSwitchMockName",
        CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
        CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
        CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
        CONF_CYCLE_MIN: 5,
        CONF_TEMP_MIN: 15,
        CONF_TEMP_MAX: 30,
        CONF_USE_WINDOW_FEATURE: False,
        CONF_USE_MOTION_FEATURE: False,
        CONF_USE_POWER_FEATURE: False,
        CONF_USE_PRESENCE_FEATURE: False,
        CONF_UNDERLYING_LIST: [SWITCH],
        CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
        CONF_TPI_COEF_INT: 0.3,
        CONF_TPI_COEF_EXT: 0.01,
        CONF_MINIMAL_ACTIVATION_DELAY: 30,
        CONF_MINIMAL_DEACTIVATION_DELAY: 0,
        CONF_SAFETY_DELAY_MIN: 5,
        CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        CONF_INVERSE_SWITCH: True,
    }
    return MockConfigEntry(domain=DOMAIN, title="TheOverSwitchMockName", unique_id="uniqueId", data=data)


async def test_inverted_switch_follows_the_heating_demand(hass: HomeAssistant, fake_underlying_switch: MockSwitch, fake_temp_sensor: MockTemperatureSensor, fake_ext_temp_sensor: MockTemperatureSensor):
    """The physical switch is off while the heater is commanded on, and on when the heater stops"""

    entity: ThermostatOverSwitch = await create_thermostat(hass, inverted_switch_entry(), "climate.theoverswitchmockname", TEMPS)
    assert entity.is_inversed
    # The heater is idle at startup, so the inverted switch rests in its on position
    assert hass.states.get(SWITCH).state == STATE_ON
    assert entity.is_device_active is False

    # A room colder than the boost target commands the heater on: the inverted switch turns off
    fake_temp_sensor.set_native_value(15)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)
    await advance(hass, entity, 1)

    assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
    assert entity.preset_mode == VThermPreset.BOOST
    assert entity.target_temperature == 21
    assert entity.cycle_scheduler._active_on_percent > 0
    assert entity.is_device_active is True
    assert hass.states.get(SWITCH).state == STATE_OFF

    # A room hotter than the target stops the demand: the inverted switch resumes its on position
    fake_temp_sensor.set_native_value(25)
    await hass.async_block_till_done()
    await advance(hass, entity, 6)

    assert entity.cycle_scheduler._active_on_percent == 0
    assert entity.is_device_active is False
    assert hass.states.get(SWITCH).state == STATE_ON

    entity.remove_thermostat()
