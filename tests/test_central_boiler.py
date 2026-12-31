# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long, too-many-lines

# Warning: when running in parellel, some test fails ramdomly. I don't find any solution to this problem

""" Test the central_configuration """
import asyncio
import logging

from datetime import datetime, timedelta, timezone

from unittest.mock import patch, AsyncMock, MagicMock, PropertyMock

from homeassistant.const import STATE_ON, STATE_OFF, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from homeassistant.config_entries import ConfigEntryState
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN

from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat.thermostat_switch import (
    ThermostatOverSwitch,
)

from custom_components.versatile_thermostat.thermostat_valve import (
    ThermostatOverValve,
)

from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)

from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI
from custom_components.versatile_thermostat.binary_sensor import (
    CentralBoilerBinarySensor,
)
from custom_components.versatile_thermostat.feature_central_boiler_manager import (
    FeatureCentralBoilerManager,
)
from custom_components.versatile_thermostat.number import (
    ActivateBoilerPowerThresholdNumber,
)

from custom_components.versatile_thermostat.sensor import NbActiveDeviceForBoilerSensor, TotalPowerActiveDeviceForBoilerSensor

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .const import *  # pylint: disable=wildcard-import, unused-wildcard-import

_LOGGER = logging.getLogger(__name__)


async def test_total_power_active_boiler_sensor_converts_to_central_unit(
    hass: HomeAssistant,
):
    """The boiler sensor must expose its internal Watts total in the central unit."""
    from custom_components.versatile_thermostat.feature_central_power_manager import (
        FeatureCentralPowerManager,
    )

    async def refresh_central_boiler_attributes():
        return None

    central_power_manager = FeatureCentralPowerManager(hass, MagicMock())
    central_power_manager._power_unit_config = POWER_UNIT_KILO_WATT
    api = MagicMock()
    api.central_power_manager = central_power_manager
    api.central_boiler_manager.refresh_central_boiler_custom_attributes = refresh_central_boiler_attributes

    first_entity = MagicMock()
    first_entity.name = "1500 W heater"
    first_entity.is_over_climate = False
    first_entity.power_manager.mean_cycle_power = 1500.0
    first_entity.activable_underlying_entities = [MagicMock(entity_id="switch.first")]
    second_entity = MagicMock()
    second_entity.name = "2 kW heater"
    second_entity.is_over_climate = False
    second_entity.power_manager.mean_cycle_power = 2000.0
    second_entity.activable_underlying_entities = [MagicMock(entity_id="switch.second")]

    sensor = object.__new__(TotalPowerActiveDeviceForBoilerSensor)
    sensor._hass = hass
    sensor._entities = [first_entity, second_entity]
    sensor._attr_translation_key = None
    sensor._attr_name = "Total active power for boiler"
    sensor.async_write_ha_state = MagicMock()

    with patch(
        "custom_components.versatile_thermostat.sensor.VersatileThermostatAPI.get_vtherm_api",
        return_value=api,
    ):
        await sensor.calculate_total_power(None)
        assert sensor.native_unit_of_measurement == UnitOfPower.KILO_WATT

    assert sensor._attr_native_value == 3.5
    assert sensor._attr_active_device_ids == ["switch.first", "switch.second"]


async def test_over_climate_power_uses_full_power_only_when_boiler_eligible(
    hass: HomeAssistant,
):
    """One eligible underlying contributes the full climate power, not a per-device share."""
    from custom_components.versatile_thermostat.feature_central_power_manager import (
        FeatureCentralPowerManager,
    )

    async def refresh_central_boiler_attributes():
        return None

    central_power_manager = FeatureCentralPowerManager(hass, MagicMock())
    api = MagicMock()
    api.central_power_manager = central_power_manager
    api.central_boiler_manager.refresh_central_boiler_custom_attributes = refresh_central_boiler_attributes

    entity = MagicMock()
    entity.name = "Climate with multiple underlyings"
    entity.is_over_climate = True
    entity.devices_calling_for_boiler = ["climate.first"]
    entity.is_sleeping = False
    entity.power_manager.mean_cycle_power = 300.0
    entity.activable_underlying_entities = [
        MagicMock(entity_id="climate.first"),
        MagicMock(entity_id="climate.second"),
    ]

    sensor = object.__new__(TotalPowerActiveDeviceForBoilerSensor)
    sensor._hass = hass
    sensor._entities = [entity]
    sensor._attr_translation_key = None
    sensor._attr_name = "Total active power for boiler"
    sensor.async_write_ha_state = MagicMock()

    with patch(
        "custom_components.versatile_thermostat.sensor.VersatileThermostatAPI.get_vtherm_api",
        return_value=api,
    ):
        await sensor.calculate_total_power(None)
        assert sensor._attr_native_value == 300
        assert sensor._attr_active_device_ids == ["climate.first"]

        entity.devices_calling_for_boiler = []
        await sensor.calculate_total_power(None)

    assert entity.power_manager.mean_cycle_power == 300
    assert sensor._attr_native_value == 0
    assert sensor._attr_active_device_ids == []


async def test_central_boiler_power_threshold_uses_the_sensor_unit(
    hass: HomeAssistant,
) -> None:
    """A central kW value must be compared to a kW boiler threshold."""
    central_boiler_manager = FeatureCentralBoilerManager(hass, MagicMock(**{"get_central_boiler_decider.return_value": None}))
    central_boiler_manager._total_power_active_entity = MagicMock(
        native_value=1.5,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
    )
    central_boiler_manager._total_power_active_threshold_number_entity = MagicMock(
        native_value=1.0,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
    )

    assert central_boiler_manager.is_total_power_active_for_boiler_exceeded is True

    central_boiler_manager._total_power_active_threshold_number_entity.native_value = 2.0

    assert central_boiler_manager.is_total_power_active_for_boiler_exceeded is False


async def test_central_boiler_power_threshold_keeps_decimal_values(
    hass: HomeAssistant,
) -> None:
    """A decimal kW threshold set on the number entity must not be truncated."""
    central_boiler_manager = FeatureCentralBoilerManager(hass, MagicMock())
    central_boiler_manager._total_power_active_threshold_number_entity = MagicMock(
        native_value=0.2,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
    )

    assert central_boiler_manager.total_power_active_for_boiler_threshold == 0.2

    central_boiler_manager._total_power_active_threshold_number_entity.native_value = 1.5

    assert central_boiler_manager.total_power_active_for_boiler_threshold == 1.5


async def test_boiler_power_threshold_restores_legacy_watts_in_kilowatts(
    hass: HomeAssistant,
) -> None:
    """A historical W threshold is converted when the central unit is now kW."""
    api = MagicMock()
    api.central_power_manager.power_unit = UnitOfPower.KILO_WATT
    number = ActivateBoilerPowerThresholdNumber(hass, "id", "name", {CONF_NAME: "name"})
    old_state = MagicMock(state="1000", attributes={})

    with (
        patch(
            "custom_components.versatile_thermostat.number.VersatileThermostatAPI.get_vtherm_api",
            return_value=api,
        ),
        patch.object(number, "async_get_last_state", AsyncMock(return_value=old_state)),
    ):
        await number.async_added_to_hass()

        assert number.native_unit_of_measurement == UnitOfPower.KILO_WATT
        assert number.native_value == 1.0


async def test_central_boiler_logs_missing_entities(hass: HomeAssistant, caplog):
    """The incomplete-manager warning names every entity that is not registered."""
    manager = FeatureCentralBoilerManager(hass, MagicMock(**{"get_central_boiler_decider.return_value": None}))
    manager._is_configured = True
    manager._nb_active_device_threshold_number_entity = MagicMock(entity_id="number.central_configuration_number_activation_threshold")
    manager._nb_active_device_number_entity = MagicMock(entity_id="sensor.central_configuration_number_of_active_devices_for_boiler")

    with caplog.at_level(logging.WARNING):
        assert manager._get_all_boiler_entity_ids(force=True) == []

    assert "Found only 2/4 entities" in caplog.text
    assert "Missing entities: power activation threshold, total active power" in caplog.text


async def test_add_a_central_config_with_boiler(
    hass: HomeAssistant,
    skip_hass_states_is_state,
):
    """Tests the clean_central_config_doubon of base_thermostat"""
    central_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheCentralConfigMockName",
        unique_id="centralConfigUniqueId",
        data=FULL_CENTRAL_CONFIG_WITH_BOILER,
    )

    central_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(central_config_entry.entry_id)
    assert central_config_entry.state is ConfigEntryState.LOADED

    entity: ThermostatOverClimate = search_entity(
        hass, "climate.thecentralconfigmockname", "climate"
    )

    assert entity is None

    assert count_entities(hass, "climate.thecentralconfigmockname", "climate") == 0

    # Test that VTherm API find the CentralConfig
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    central_configuration = api.find_central_configuration()
    assert central_configuration is not None

    central_boiler_manager = api.central_boiler_manager
    assert central_boiler_manager is not None

    # Test that VTherm API have any central boiler entities
    assert central_boiler_manager.nb_active_device_for_boiler == 0

    assert central_boiler_manager.nb_active_device_for_boiler_threshold == 0  # the default value is 0

    assert central_boiler_manager.total_power_active_for_boiler == 0  # the default value is 0
    assert central_boiler_manager.total_power_active_for_boiler_threshold == 0  # the default value is 0


async def test_update_central_boiler_state_simple(
    hass: HomeAssistant,
    init_central_config_with_boiler_fixture,
    fake_underlying_switch,
):
    switch1 = fake_underlying_switch
    """Test that the central boiler state behavior in a full normal conditions (with no mock)"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    # switch1 = MockSwitch(hass, "switch1", "theSwitch1")
    # await register_mock_entity(hass, switch1, SWITCH_DOMAIN)

    switch_pompe_chaudiere = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, switch_pompe_chaudiere, SWITCH_DOMAIN)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverSwitchMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 7,
            CONF_TEMP_MAX: 18,
            # "frost_temp": 7,
            # "eco_temp": 17,
            # "comfort_temp": 18,
            # "boost_temp": 21,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [switch1.entity_id],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_INVERSE_SWITCH: False,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_TPI_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
            CONF_DEVICE_POWER: 1500,
        },
    )

    #
    # 0. start a heater because the temp is low
    #
    entity: ThermostatOverSwitch = await create_thermostat(hass, entry, "climate.theoverswitchmockname", temps=default_temperatures)
    assert entity
    assert entity.name == "TheOverSwitchMockName"
    assert entity.is_over_switch
    assert entity.underlying_entities[0].entity_id == "switch.mock_switch"

    api.central_boiler_manager._set_nb_active_device_threshold(1)
    api.central_boiler_manager._set_total_power_active_threshold(1000)
    await hass.async_block_till_done()

    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 1
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 0)

    assert api.central_boiler_manager.total_power_active_for_boiler_threshold == 1000
    assert api.central_boiler_manager.total_power_active_for_boiler == 0

    # check custom attributes of boiler binary sensor
    boiler_binary_sensor: CentralBoilerBinarySensor = search_entity(hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor")
    assert boiler_binary_sensor is not None
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_OFF
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_configured"] is True
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_ready"] is True
    central_boiler_manager_attributes = boiler_binary_sensor.extra_state_attributes.get("central_boiler_manager")
    assert central_boiler_manager_attributes is not None
    assert central_boiler_manager_attributes["is_on"] is False
    assert central_boiler_manager_attributes["service_activate"] == {
        "service_domain": "switch",
        "service_name": "turn_on",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["service_deactivate"] == {
        "service_domain": "switch",
        "service_name": "turn_off",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["nb_active_device_for_boiler"] == 0
    assert central_boiler_manager_attributes["nb_active_device_for_boiler_threshold"] == 1
    assert central_boiler_manager_attributes["total_power_active_for_boiler"] == 0
    assert central_boiler_manager_attributes["total_power_active_for_boiler_threshold"] == 1000

    # Force the VTherm to heat
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)
    # set temp to 23 to avoid heating and turn on the heater and the boiler
    await send_temperature_change_event(entity, 23, now)
    await send_ext_temperature_change_event(entity, 19, now)

    assert entity.hvac_mode == VThermHvacMode_HEAT

    assert boiler_binary_sensor is not None
    assert boiler_binary_sensor.state == STATE_OFF

    nb_device_active_sensor: NbActiveDeviceForBoilerSensor = search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")
    assert nb_device_active_sensor is not None
    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    total_power_active_sensor: TotalPowerActiveDeviceForBoilerSensor = search_entity(hass, "sensor.central_configuration_total_active_power_for_boiler", "sensor")
    assert total_power_active_sensor is not None
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    # check custom attributes of boiler binary sensor
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_OFF
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_configured"] is True
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_ready"] is True
    central_boiler_manager_attributes = boiler_binary_sensor.extra_state_attributes.get("central_boiler_manager")
    assert central_boiler_manager_attributes is not None
    assert central_boiler_manager_attributes["is_on"] is False
    assert central_boiler_manager_attributes["service_activate"] == {
        "service_domain": "switch",
        "service_name": "turn_on",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["service_deactivate"] == {
        "service_domain": "switch",
        "service_name": "turn_off",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["nb_active_device_for_boiler"] == 0
    assert central_boiler_manager_attributes["nb_active_device_for_boiler_threshold"] == 1
    assert central_boiler_manager_attributes["total_power_active_for_boiler"] == 0
    assert central_boiler_manager_attributes["total_power_active_for_boiler_threshold"] == 1000

    #
    # 1. start a heater because the temp is low
    #
    _LOGGER.debug("---- 1. Turn on the switch1")
    now = now + timedelta(minutes=1)
    await entity.cycle_scheduler.cancel_cycle()
    await send_temperature_change_event(entity, 10, now)

    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.HEATING)

    # Radiator and central boiler is on
    assert switch1.is_on
    assert switch_pompe_chaudiere.is_on

    # There should be one device active
    assert entity.is_initialized is True
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 1)

    # boiler binary sensor is on
    assert boiler_binary_sensor.state == STATE_ON

    assert nb_device_active_sensor.state == 1
    assert nb_device_active_sensor.active_device_ids == ["switch.mock_switch"]

    assert total_power_active_sensor.state == 1500
    assert total_power_active_sensor.active_device_ids == ["switch.mock_switch"]

    # check custom attributes of boiler binary sensor
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_ON
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_configured"] is True
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_ready"] is True
    central_boiler_manager_attributes = boiler_binary_sensor.extra_state_attributes.get("central_boiler_manager")
    assert central_boiler_manager_attributes is not None
    assert central_boiler_manager_attributes["is_on"] is True
    assert central_boiler_manager_attributes["service_activate"] == {
        "service_domain": "switch",
        "service_name": "turn_on",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["service_deactivate"] == {
        "service_domain": "switch",
        "service_name": "turn_off",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["nb_active_device_for_boiler"] == 1
    assert central_boiler_manager_attributes["nb_active_device_for_boiler_threshold"] == 1
    assert central_boiler_manager_attributes["total_power_active_for_boiler"] == 1500
    assert central_boiler_manager_attributes["total_power_active_for_boiler_threshold"] == 1000

    #
    # 2. stop a heater by changing the preset
    #
    await entity.async_set_preset_mode(VThermPreset.FROST)
    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.IDLE)

    # Radiator and central boiler is off
    assert not switch1.is_on

    # Wait for all propagations
    await wait_for_local_condition(lambda: not switch_pompe_chaudiere.is_on)
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 0)
    await wait_for_local_condition(lambda: boiler_binary_sensor.state == STATE_OFF)

    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    # check custom attributes of boiler binary sensor
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_OFF
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_configured"] is True
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_ready"] is True
    central_boiler_manager_attributes = boiler_binary_sensor.extra_state_attributes.get("central_boiler_manager")
    assert central_boiler_manager_attributes is not None
    assert central_boiler_manager_attributes["is_on"] is False
    assert central_boiler_manager_attributes["service_activate"] == {
        "service_domain": "switch",
        "service_name": "turn_on",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["service_deactivate"] == {
        "service_domain": "switch",
        "service_name": "turn_off",
        "entity_domain": "switch",
        "entity_name": "pompe_chaudiere",
        "entity_id": "switch.pompe_chaudiere",
        "data": {},
    }
    assert central_boiler_manager_attributes["nb_active_device_for_boiler"] == 0
    assert central_boiler_manager_attributes["nb_active_device_for_boiler_threshold"] == 1
    assert central_boiler_manager_attributes["total_power_active_for_boiler"] == 0
    assert central_boiler_manager_attributes["total_power_active_for_boiler_threshold"] == 1000

    entity.remove_thermostat()


# @pytest.mark.skip(reason="This test don't work when execute in // of other tests. It should be run alone")
async def test_update_central_boiler_state_multiple(
    hass: HomeAssistant,
    # skip_hass_states_is_state,
    init_central_config_with_boiler_fixture,
):
    """Test that the central boiler state behavoir"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    switch1 = MockSwitch(hass, "switch1", "theSwitch1")
    await register_mock_entity(hass, switch1, SWITCH_DOMAIN)
    assert switch1.is_on is False

    switch2 = MockSwitch(hass, "switch2", "theSwitch2")
    await register_mock_entity(hass, switch2, SWITCH_DOMAIN)
    assert switch2.is_on is False

    switch3 = MockSwitch(hass, "switch3", "theSwitch3")
    await register_mock_entity(hass, switch3, SWITCH_DOMAIN)
    assert switch3.is_on is False

    switch4 = MockSwitch(hass, "switch4", "theSwitch4")
    await register_mock_entity(hass, switch4, SWITCH_DOMAIN)
    assert switch4.is_on is False

    switch_pompe_chaudiere = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, switch_pompe_chaudiere, SWITCH_DOMAIN)
    assert switch_pompe_chaudiere.is_on is False

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverSwitchMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [
                switch1.entity_id,
                switch2.entity_id,
                switch3.entity_id,
                switch4.entity_id,
            ],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_INVERSE_SWITCH: False,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_TPI_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
            CONF_DEVICE_POWER: 1500,
        },
    )

    entity: ThermostatOverSwitch = await create_thermostat(hass, entry, "climate.theoverswitchmockname", temps=default_temperatures)
    assert entity
    assert entity.name == "TheOverSwitchMockName"
    assert entity.is_over_switch
    assert entity.underlying_entities[0].entity_id == "switch.switch1"
    assert entity.underlying_entities[1].entity_id == "switch.switch2"
    assert entity.underlying_entities[2].entity_id == "switch.switch3"
    assert entity.underlying_entities[3].entity_id == "switch.switch4"
    assert entity.device_actives == []

    api.central_boiler_manager._set_nb_active_device_threshold(1)
    api.central_boiler_manager._set_total_power_active_threshold(1000)
    await hass.async_block_till_done()

    nb_device_active_sensor: NbActiveDeviceForBoilerSensor = search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")
    assert nb_device_active_sensor is not None
    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    total_power_active_sensor: TotalPowerActiveDeviceForBoilerSensor = search_entity(hass, "sensor.central_configuration_total_active_power_for_boiler", "sensor")
    assert total_power_active_sensor is not None
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    # set temp to 23 to avoid heating and turn on the heater and the boiler

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)
    await send_temperature_change_event(entity, 23, now)

    # Force the VTherm to heat
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)

    assert entity.hvac_mode == VThermHvacMode_HEAT
    assert switch_pompe_chaudiere.is_on is False

    # 0. set threshold to 3
    api.central_boiler_manager._set_nb_active_device_threshold(3)
    await hass.async_block_till_done()
    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 3

    boiler_binary_sensor: CentralBoilerBinarySensor = search_entity(
        hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor"
    )
    assert boiler_binary_sensor is not None
    assert boiler_binary_sensor.state == STATE_OFF

    # check custom attributes of boiler binary sensor
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_OFF
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_configured"] is True
    assert boiler_binary_sensor.extra_state_attributes["is_central_boiler_ready"] is True
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is False
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 0
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler_threshold"] == 3
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 0
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler_threshold"] == 1000

    async def wait_for_boiler(nb_active: int, boiler_state: str, total_power: int = 0):
        """Wait until the boiler sensors reflect the expected active devices"""
        await wait_for_local_condition(
            lambda: api.central_boiler_manager.nb_active_device_for_boiler == nb_active
            and nb_device_active_sensor.state == nb_active
            and boiler_binary_sensor.state == boiler_state
            and total_power_active_sensor.state == total_power,
            hass=hass,
        )

    #
    # 1. start a first heater
    #
    assert switch1.is_on is False
    await switch1.async_turn_on()
    switch1.async_write_ha_state()
    await hass.async_block_till_done()
    await wait_for_boiler(1, STATE_OFF)

    assert entity.hvac_action == HVACAction.HEATING
    assert entity.device_actives == ["switch.switch1"]

    assert api.central_boiler_manager.nb_active_device_for_boiler == 1
    assert boiler_binary_sensor.state == STATE_OFF

    assert nb_device_active_sensor.state == 1
    assert nb_device_active_sensor.active_device_ids == ["switch.switch1"]

    # on_percent is 0
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is False
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is False

    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_OFF
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is False
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 1
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 0

    #
    # 2. start a 2nd heater
    #
    assert switch2.is_on is False
    await switch2.async_turn_on()
    switch2.async_write_ha_state()
    await hass.async_block_till_done()
    await wait_for_boiler(2, STATE_OFF)

    assert entity.hvac_action == HVACAction.HEATING
    assert entity.device_actives == ["switch.switch1", "switch.switch2"]

    assert api.central_boiler_manager.nb_active_device_for_boiler == 2
    assert boiler_binary_sensor.state == STATE_OFF

    assert nb_device_active_sensor.state == 2
    assert nb_device_active_sensor.active_device_ids == [
        "switch.switch1",
        "switch.switch2",
    ]

    # on_percent is still 0
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is False
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is False

    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_OFF
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is False
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 2
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 0

    #
    # 3. start a 3rd heater -> that will start the boiler
    #
    assert switch3.is_on is False
    await switch3.async_turn_on()
    switch3.async_write_ha_state()
    await hass.async_block_till_done()
    await wait_for_boiler(3, STATE_ON)

    assert entity.hvac_action == HVACAction.HEATING

    assert api.central_boiler_manager.nb_active_device_for_boiler == 3
    assert boiler_binary_sensor.state == STATE_ON

    assert nb_device_active_sensor.state == 3
    assert nb_device_active_sensor.active_device_ids == [
        "switch.switch1",
        "switch.switch2",
        "switch.switch3",
    ]

    # on_percent is 0
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is True
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is False

    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_ON
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is True
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 3
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 0

    #
    # 4. start a 4th heater. Nothing more
    #
    assert switch4.is_on is False
    await switch4.async_turn_on()
    switch4.async_write_ha_state()
    await hass.async_block_till_done()
    await wait_for_boiler(4, STATE_ON)

    assert entity.hvac_action == HVACAction.HEATING

    assert api.central_boiler_manager.nb_active_device_for_boiler == 4
    assert boiler_binary_sensor.state == STATE_ON

    assert nb_device_active_sensor.state == 4
    assert nb_device_active_sensor.active_device_ids == ["switch.switch1", "switch.switch2", "switch.switch3", "switch.switch4"]

    # on_percent is 0
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is True
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is False

    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_ON
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is True
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 4
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 0

    #
    # 5. stop a heater
    #
    assert switch1.is_on is True
    await switch1.async_turn_off()
    switch1.async_write_ha_state()
    await hass.async_block_till_done()
    await wait_for_boiler(3, STATE_ON)

    assert entity.hvac_action == HVACAction.HEATING

    assert api.central_boiler_manager.nb_active_device_for_boiler == 3
    assert boiler_binary_sensor.state == STATE_ON

    assert nb_device_active_sensor.state == 3
    assert nb_device_active_sensor.active_device_ids == [
        "switch.switch2",
        "switch.switch3",
        "switch.switch4",
    ]

    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is True
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is False

    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_ON
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is True
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 3
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 0

    #
    # 6. stop a 2nd heater -> boiler will be off
    #
    assert switch4.is_on is True
    await switch4.async_turn_off()
    switch4.async_write_ha_state()
    await hass.async_block_till_done()
    await wait_for_boiler(2, STATE_OFF)

    assert entity.hvac_action == HVACAction.HEATING

    assert api.central_boiler_manager.nb_active_device_for_boiler == 2
    assert boiler_binary_sensor.state == STATE_OFF

    assert nb_device_active_sensor.state == 2
    assert nb_device_active_sensor.active_device_ids == [
        "switch.switch2",
        "switch.switch3",
    ]

    # on_percent is 0
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is False
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is False

    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_OFF
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is False
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 2
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 0

    #
    # 7. stop all heaters and set temperature to a low level so that on_percent is at 50%
    #
    api.central_boiler_manager._set_total_power_active_threshold(750)
    api.central_boiler_manager._set_nb_active_device_threshold(2)
    assert switch2.is_on is True
    await switch2.async_turn_off()
    switch2.async_write_ha_state()

    assert switch3.is_on is True
    await switch3.async_turn_off()
    switch3.async_write_ha_state()

    await send_temperature_change_event(entity, 20, now + timedelta(minutes=10))
    await wait_for_boiler(2, STATE_ON, total_power=750)

    assert entity.hvac_action == HVACAction.HEATING
    # Circular offsets: cycle=300s, 4 underlyings, step=75s
    # on_percent=0.5, on_time=150s. Offsets: [0, 75, 150, 225]
    # Under 0 (switch1): on_t=0,   off_t=150 → ON in [0,150)     → ON at t=0
    # Under 1 (switch2): on_t=75,  off_t=225 → ON in [75,225)    → OFF at t=0
    # Under 2 (switch3): on_t=150, off_t=0   → ON in [150,300)   → OFF at t=0
    # Under 3 (switch4): on_t=225, off_t=75  → ON wraps [225,300)∪[0,75) → ON at t=0
    assert api.central_boiler_manager.nb_active_device_for_boiler == 2

    # At t=0: switch1 (offset 0) and switch4 (wrap-around) are ON
    assert nb_device_active_sensor.state == 2
    assert nb_device_active_sensor.active_device_ids == ["switch.switch1", "switch.switch4"]

    # on_percent is 50
    assert entity.power_percent == 50
    assert total_power_active_sensor.state == 750
    assert total_power_active_sensor.active_device_ids == ["switch.switch1", "switch.switch2", "switch.switch3", "switch.switch4"]
    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is True
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is True

    # check custom attributes of boiler binary sensor
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_state"] == STATE_ON
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["is_on"] is True
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["nb_active_device_for_boiler"] == 2
    assert boiler_binary_sensor.extra_state_attributes["central_boiler_manager"]["total_power_active_for_boiler"] == 750

    entity.remove_thermostat()


# @pytest.mark.skip(reason="This test don't work when execute in // of other tests. It should be run alone")
@pytest.mark.parametrize(
    (
        "min_opening_degrees",
        "max_opening_degrees",
        "max_closing_degree",
        "opening_threshold_degree",
        "valve_max",
        "expected_valve_opening",
    ),
    [
        ("", "", 100, 0, 100, 100),
        ("", "70", 100, 0, 100, 70),
        ("15", "70", 100, 0, 100, 70),
        ("10", "50", 100, 60, 100, 50),
        ("", "", 100, 30, 100, 100),
        ("", "", 100, 0, 90, 90),
        ("15", "70", 90, 30, 100, 70),
    ],
)
async def test_update_central_boiler_state_simple_valve(
    hass: HomeAssistant,
    # skip_hass_states_is_state,
    init_central_config_with_boiler_fixture,
    min_opening_degrees: str,
    max_opening_degrees: str,
    max_closing_degree: int,
    opening_threshold_degree: int,
    valve_max: int,
    expected_valve_opening: int,
):
    """Test that the central boiler state behavoir"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    valve1 = MockNumber(hass, "valve1", "theValve1", max=valve_max)
    await register_mock_entity(hass, valve1, NUMBER_DOMAIN)

    switch_pompe_chaudiere = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, switch_pompe_chaudiere, SWITCH_DOMAIN)
    assert switch_pompe_chaudiere.is_on is False

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverValveMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverValveMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [valve1.entity_id],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_INVERSE_SWITCH: False,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_TPI_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
            CONF_DEVICE_POWER: 1500,
            CONF_MIN_OPENING_DEGREES: min_opening_degrees,
            CONF_MAX_OPENING_DEGREES: max_opening_degrees,
            CONF_MAX_CLOSING_DEGREE: max_closing_degree,
            CONF_OPENING_THRESHOLD_DEGREE: opening_threshold_degree,
        },
    )

    entity: ThermostatOverValve = await create_thermostat(hass, entry, "climate.theovervalvemockname", temps=default_temperatures)
    assert entity
    assert entity.name == "TheOverValveMockName"
    assert entity.is_over_valve
    assert entity.underlying_entities[0].entity_id == "number.valve1"

    api.central_boiler_manager._set_nb_active_device_threshold(0)
    api.central_boiler_manager._set_total_power_active_threshold(1000)
    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 0
    assert api.central_boiler_manager.total_power_active_for_boiler_threshold == 1000

    assert (nb_device_active_sensor := search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")) is not None
    assert (total_power_active_sensor := search_entity(hass, "sensor.central_configuration_total_active_power_for_boiler", "sensor")) is not None

    # Force the VTherm to heat
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    assert entity.hvac_mode == VThermHvacMode_HEAT
    assert entity.device_actives == []

    boiler_binary_sensor: CentralBoilerBinarySensor = search_entity(
        hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor"
    )
    assert boiler_binary_sensor is not None
    assert boiler_binary_sensor.state == STATE_OFF

    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    # 1. start a valve
    await send_temperature_change_event(entity, 10, now)
    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.HEATING, 10)
    await wait_for_local_condition(lambda: entity.device_actives == ["number.valve1"], 10)
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 1, 10)
    await wait_for_local_condition(lambda: boiler_binary_sensor.state == STATE_ON, 10)
    await wait_for_local_condition(lambda: nb_device_active_sensor.state == 1, 10)
    await wait_for_local_condition(lambda: total_power_active_sensor.state == 1500, 10)

    assert entity.device_actives == ["number.valve1"]
    assert nb_device_active_sensor.active_device_ids == ["number.valve1"]
    assert total_power_active_sensor.active_device_ids == ["number.valve1"]

    # A sleeping valve remains physically open but must never request the boiler.
    await entity.service_set_hvac_mode_sleep()
    await wait_for_local_condition(
        lambda: valve1.native_value == expected_valve_opening, 10
    )
    await wait_for_local_condition(
        lambda: api.central_boiler_manager.nb_active_device_for_boiler == 0, 10
    )
    await wait_for_local_condition(lambda: boiler_binary_sensor.state == STATE_OFF, 10)
    await wait_for_local_condition(lambda: nb_device_active_sensor.state == 0, 10)
    await wait_for_local_condition(lambda: total_power_active_sensor.state == 0, 10)

    assert entity.vtherm_hvac_mode is VThermHvacMode_SLEEP
    assert entity.device_actives == []
    assert entity.nb_device_actives == 0
    assert nb_device_active_sensor.active_device_ids == []
    assert total_power_active_sensor.active_device_ids == []

    entity.remove_thermostat()


async def test_central_boiler_over_valve_floor_and_initial_state_catchup(
    hass: HomeAssistant,
    init_central_config_with_boiler_fixture,
):
    """A valve at its physical floor must not heat or request the boiler."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)

    valve = MockNumber(hass, "floor_valve", "FloorValve")
    await register_mock_entity(hass, valve, NUMBER_DOMAIN)
    boiler = MockSwitch(hass, "pompe_chaudiere", "FloorBoiler")
    await register_mock_entity(hass, boiler, SWITCH_DOMAIN)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="FloorValveThermostat",
        unique_id="floorValveThermostat",
        data={
            CONF_NAME: "FloorValveThermostat",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [valve.entity_id],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_TPI_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
            CONF_DEVICE_POWER: 1500,
            CONF_MIN_OPENING_DEGREES: "10",
            CONF_MAX_OPENING_DEGREES: "100",
            CONF_MAX_CLOSING_DEGREE: 60,
            CONF_OPENING_THRESHOLD_DEGREE: 30,
        },
    )

    entity: ThermostatOverValve = await create_thermostat(hass, entry, "climate.floorvalvethermostat", temps=default_temperatures)
    api.central_boiler_manager._set_nb_active_device_threshold(0)
    api.central_boiler_manager._set_total_power_active_threshold(1000)

    boiler_sensor: CentralBoilerBinarySensor = search_entity(hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor")
    nb_device_sensor: NbActiveDeviceForBoilerSensor = search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")
    assert boiler_sensor is not None
    assert nb_device_sensor is not None

    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)
    now = datetime.now(tz=get_tz(hass))

    await send_temperature_change_event(entity, 10, now)
    await wait_for_local_condition(lambda: valve.native_value == 100, 10)
    await wait_for_local_condition(lambda: boiler.is_on, 10)

    # CA-F1: a zero TPI demand leaves the valve at the 40% physical floor.
    await send_temperature_change_event(entity, 30, now + timedelta(minutes=1))
    await wait_for_local_condition(lambda: valve.native_value == 40, 10)
    await wait_for_local_condition(lambda: not boiler.is_on, 10)
    await wait_for_local_condition(lambda: nb_device_sensor.state == 0, 10)

    assert entity.hvac_action is HVACAction.IDLE
    assert entity.device_actives == []
    assert nb_device_sensor.active_device_ids == []

    # CA-F3: simulate the first observed valve state after a restart. The
    # thermostat still has a real TPI demand, while the valve is at its floor.
    await send_temperature_change_event(entity, 10, now + timedelta(minutes=2))
    await wait_for_local_condition(lambda: valve.native_value == 100, 10)
    valve.set_native_value(40)
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: entity.device_actives == [], 10)

    await entity.underlying_entity(0).check_initial_state()
    await wait_for_local_condition(lambda: valve.native_value == 100, 10)
    await wait_for_local_condition(lambda: boiler.is_on, 10)
    await wait_for_local_condition(lambda: nb_device_sensor.state == 1, 10)

    assert entity.hvac_action is HVACAction.HEATING
    assert entity.device_actives == [valve.entity_id]
    assert nb_device_sensor.active_device_ids == [valve.entity_id]

    entity.remove_thermostat()


# @pytest.mark.skip(reason="This test don't work when execute in // of other tests. It should be run alone")
async def test_update_central_boiler_state_simple_climate(
    hass: HomeAssistant,
    # skip_hass_states_is_state,
    init_central_config_with_boiler_fixture,
):
    """Test that the central boiler state behavoir"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    climate1 = MockClimate(hass, "climate1", "theClimate1")
    await register_mock_entity(hass, climate1, CLIMATE_DOMAIN)

    switch_pompe_chaudiere = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, switch_pompe_chaudiere, SWITCH_DOMAIN)
    assert switch_pompe_chaudiere.is_on is False

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [climate1.entity_id],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
        },
    )

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps=default_temperatures)
    assert entity
    assert entity.name == "TheOverClimateMockName"
    assert entity.is_over_climate
    assert entity.underlying_entities[0].entity_id == "climate.climate1"

    api.central_boiler_manager._set_nb_active_device_threshold(1)
    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 1
    assert api.central_boiler_manager.nb_active_device_for_boiler == 0

    assert (nb_device_active_sensor := search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")) is not None
    assert (total_power_active_sensor := search_entity(hass, "sensor.central_configuration_total_active_power_for_boiler", "sensor")) is not None

    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    # Force the VTherm to heat
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    await send_temperature_change_event(entity, 25, now)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.FROST)
    await wait_for_local_condition(
        lambda: entity.device_actives == [], hass=hass
    )

    assert entity.hvac_mode == VThermHvacMode_HEAT
    assert entity.device_actives == []

    boiler_binary_sensor: CentralBoilerBinarySensor = search_entity(
        hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor"
    )
    assert boiler_binary_sensor is not None
    assert boiler_binary_sensor.state == STATE_OFF

    # 1. start a climate
    now = now + timedelta(minutes=10)
    await send_temperature_change_event(entity, 10, now)
    await entity.async_set_preset_mode(VThermPreset.COMFORT)
    # Simulate that the climate is heating
    climate1.set_hvac_mode(VThermHvacMode_HEAT)
    climate1.set_hvac_action(HVACAction.HEATING)
    climate1.async_write_ha_state()
    # Wait for state event propagation
    await asyncio.sleep(0.5)

    assert entity.hvac_action == HVACAction.HEATING
    assert entity.device_actives == ["climate.climate1"]

    assert api.central_boiler_manager.nb_active_device_for_boiler == 1
    assert boiler_binary_sensor.state == STATE_ON

    assert nb_device_active_sensor.state == 1
    assert nb_device_active_sensor.active_device_ids == [
        "climate.climate1",
    ]

    # Power is not configured
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    # 2. stop a climate
    await send_temperature_change_event(entity, 25, now)
    climate1.set_hvac_mode(VThermHvacMode_HEAT)
    climate1.set_hvac_action(HVACAction.IDLE)
    climate1.async_write_ha_state()
    # Wait for state event propagation
    await asyncio.sleep(0.5)

    assert entity.hvac_action == HVACAction.IDLE
    assert entity.device_actives == []

    assert api.central_boiler_manager.nb_active_device_for_boiler == 0
    assert boiler_binary_sensor.state == STATE_OFF

    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    # Power is not configured
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    entity.remove_thermostat()


async def test_update_central_boiler_state_simple_climate_power(
    hass: HomeAssistant,
    # skip_hass_states_is_state,
    init_central_config_with_boiler_fixture,
):
    """Test that the central boiler state behavoir"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    climate1 = MockClimate(hass, "climate1", "theClimate1")
    await register_mock_entity(hass, climate1, CLIMATE_DOMAIN)

    switch_pompe_chaudiere = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, switch_pompe_chaudiere, SWITCH_DOMAIN)
    assert switch_pompe_chaudiere.is_on is False

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [climate1.entity_id],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
            CONF_DEVICE_POWER: 1001,
        },
    )

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps=default_temperatures)
    assert entity
    assert entity.name == "TheOverClimateMockName"
    assert entity.is_over_climate
    assert entity.underlying_entities[0].entity_id == "climate.climate1"

    api.central_boiler_manager._set_nb_active_device_threshold(0)
    api.central_boiler_manager._set_total_power_active_threshold(1000)
    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 0
    assert api.central_boiler_manager.nb_active_device_for_boiler == 0
    assert api.central_boiler_manager.total_power_active_for_boiler_threshold == 1000
    assert api.central_boiler_manager.total_power_active_for_boiler == 0

    assert (nb_device_active_sensor := search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")) is not None
    assert (total_power_active_sensor := search_entity(hass, "sensor.central_configuration_total_active_power_for_boiler", "sensor")) is not None

    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    # Force the VTherm to heat
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    await send_temperature_change_event(entity, 25, now)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.FROST)
    await wait_for_local_condition(
        lambda: entity.device_actives == [], hass=hass
    )

    assert entity.hvac_mode == VThermHvacMode_HEAT
    assert entity.device_actives == []

    boiler_binary_sensor: CentralBoilerBinarySensor = search_entity(hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor")
    assert boiler_binary_sensor is not None
    assert boiler_binary_sensor.state == STATE_OFF

    # 1. start a climate
    now = now + timedelta(minutes=10)
    await send_temperature_change_event(entity, 10, now)
    await entity.async_set_preset_mode(VThermPreset.COMFORT)
    # Simulate that the climate is heating
    climate1.set_hvac_mode(VThermHvacMode_HEAT)
    climate1.set_hvac_action(HVACAction.HEATING)
    climate1.async_write_ha_state()
    # Wait for state event propagation
    await asyncio.sleep(0.5)

    assert entity.hvac_action == HVACAction.HEATING
    assert entity.device_actives == ["climate.climate1"]

    assert api.central_boiler_manager.nb_active_device_for_boiler == 1
    assert api.central_boiler_manager.total_power_active_for_boiler == 1001
    assert boiler_binary_sensor.state == STATE_ON

    assert nb_device_active_sensor.state == 1
    assert nb_device_active_sensor.active_device_ids == [
        "climate.climate1",
    ]

    # Power is not configured
    assert total_power_active_sensor.state == 1001
    assert total_power_active_sensor.active_device_ids == ["climate.climate1"]

    # 2. stop a climate
    await send_temperature_change_event(entity, 25, now)
    climate1.set_hvac_mode(VThermHvacMode_HEAT)
    climate1.set_hvac_action(HVACAction.IDLE)
    climate1.async_write_ha_state()
    # Wait for state event propagation
    await asyncio.sleep(0.5)

    assert entity.hvac_action == HVACAction.IDLE
    assert entity.device_actives == []

    assert api.central_boiler_manager.nb_active_device_for_boiler == 0
    assert boiler_binary_sensor.state == STATE_OFF

    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []

    # Power is not configured
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    entity.remove_thermostat()


# @pytest.mark.skip(reason="This test don't work when execute in // of other tests. It should be run alone")
async def test_update_central_boiler_state_simple_climate_valve_regulation(
    hass: HomeAssistant, init_central_config_with_boiler_fixture, fake_underlying_climate, fake_temp_sensor, fake_ext_temp_sensor
):
    """Test that the central boiler state behavior with a climate with valve regulation"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    switch_pompe_chaudiere = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, switch_pompe_chaudiere, SWITCH_DOMAIN)
    assert switch_pompe_chaudiere.is_on is False

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: True,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_OPENING_DEGREE_LIST: ["number.mock_opening_degree"],
            CONF_CLOSING_DEGREE_LIST: [],
            CONF_OFFSET_CALIBRATION_LIST: [],
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USE_POWER_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
            CONF_DEVICE_POWER: 1500,
        },
    )

    fake_opening_degree = await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=0, min=0, max=100)
    await hass.async_block_till_done()

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps=default_temperatures)
    assert entity
    assert entity.name == "TheOverClimateMockName"
    assert entity.is_over_climate
    assert entity.underlying_entities[0].entity_id == "climate.mock_climate"

    # Boiler will be started only if 2 devices are active or more than 1000W (1 valve)
    api.central_boiler_manager._set_nb_active_device_threshold(2)
    api.central_boiler_manager._set_total_power_active_threshold(1000)
    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 2
    assert api.central_boiler_manager.total_power_active_for_boiler_threshold == 1000

    assert (nb_device_active_sensor := search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")) is not None
    assert (total_power_active_sensor := search_entity(hass, "sensor.central_configuration_total_active_power_for_boiler", "sensor")) is not None

    assert nb_device_active_sensor.state == 0
    assert nb_device_active_sensor.active_device_ids == []
    assert total_power_active_sensor.state == 0
    assert total_power_active_sensor.active_device_ids == []

    # Force the VTherm to heat
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)
    entity._set_now(now)

    fake_temp_sensor.set_native_value(30)
    fake_ext_temp_sensor.set_native_value(18)
    # await send_temperature_change_event(entity, 30, now)
    # await send_ext_temperature_change_event(entity, 18, now)
    await hass.async_block_till_done()

    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)

    # the VTherm should not heat now
    assert entity.hvac_mode == VThermHvacMode_HEAT
    # a valve at 0 is considered as OFF
    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.OFF, 10)
    assert entity.activable_underlying_entities[0]._percent_open == 0
    await wait_for_local_condition(lambda: entity.device_actives == [])

    boiler_binary_sensor: CentralBoilerBinarySensor = search_entity(hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor")
    assert boiler_binary_sensor is not None
    assert boiler_binary_sensor.state == STATE_OFF

    # 1. start a climate with not 100% open degree
    fake_opening_degree.set_native_value(100)

    now = now + timedelta(minutes=1)
    entity._set_now(now)

    # in Boost setpoint is 21°C
    fake_temp_sensor.set_native_value(19.5)
    await hass.async_block_till_done()
    # await send_temperature_change_event(entity, 19.5, now)

    # we have to simulate the climate also else the test don't work
    fake_underlying_climate.set_hvac_mode(VThermHvacMode_HEAT)
    fake_underlying_climate.set_hvac_action(HVACAction.HEATING)
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.HEATING, 10)
    await wait_for_local_condition(lambda: entity.device_actives == ["number.mock_opening_degree"], 10)
    await wait_for_local_condition(lambda: nb_device_active_sensor.state == 1, 10)
    await wait_for_local_condition(lambda: total_power_active_sensor.state == 1125, 10)
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 1, 10)
    await wait_for_local_condition(lambda: boiler_binary_sensor.state == STATE_ON, 10)

    assert nb_device_active_sensor.active_device_ids == [
        "number.mock_opening_degree",
    ]

    assert entity.on_percent == 0.75  # (21-19.5)*0.3 + (21-18)*0.1 = 0.75
    assert total_power_active_sensor.active_device_ids == [
        "number.mock_opening_degree",
    ]

    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is False
    assert api.central_boiler_manager.is_total_power_active_for_boiler_exceeded is True

    # 2. stop a climate

    # await send_temperature_change_event(entity, 25, now)
    fake_temp_sensor.set_native_value(25)
    await hass.async_block_till_done()

    fake_underlying_climate.set_hvac_mode(VThermHvacMode_HEAT)
    fake_underlying_climate.set_hvac_action(HVACAction.IDLE)
    fake_opening_degree.set_native_value(0)

    # Wait for state event propagation
    await hass.async_block_till_done()

    # The underlying is idle and the reported valve opening is closed.
    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.IDLE, 10)
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 0, 10)
    await wait_for_local_condition(lambda: boiler_binary_sensor.state == STATE_OFF, 10)
    await wait_for_local_condition(lambda: nb_device_active_sensor.state == 0, 10)
    await wait_for_local_condition(lambda: total_power_active_sensor.state == 0, 10)
    assert entity.device_actives == []
    assert nb_device_active_sensor.active_device_ids == []
    assert total_power_active_sensor.active_device_ids == []

    entity.remove_thermostat()


async def test_bug_339(
    hass: HomeAssistant,
    init_central_config_with_boiler_fixture,
):
    """Test that the counter of active Vtherm in central boiler is
    correctly updated with underlying is in auto and device is active
    """

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    climate1 = await create_and_register_mock_climate(
        hass,
        "climate1",
        "theClimate1",
        hvac_mode=VThermHvacMode_AUTO,
        hvac_modes=[VThermHvacMode_AUTO, VThermHvacMode_OFF, VThermHvacMode_HEAT, VThermHvacMode_COOL],
        hvac_action=HVACAction.HEATING,
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            "frost_temp": 10,
            "eco_temp": 17,
            "comfort_temp": 18,
            "boost_temp": 21,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [climate1.entity_id],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: True,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
        },
    )

    entity: ThermostatOverValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert entity
    assert entity.name == "TheOverClimateMockName"
    assert entity.is_over_climate
    assert entity.underlying_entities[0].entity_id == "climate.climate1"
    api.central_boiler_manager._set_nb_active_device_threshold(1)
    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 1

    assert (nb_device_active_sensor := search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")) is not None

    await entity.async_set_hvac_mode(VThermHvacMode_AUTO)
    # Simulate a state change in underlying
    await nb_device_active_sensor.calculate_nb_active_devices(None)

    # The VTherm should be active
    assert entity.underlying_entity(0).is_device_active is True
    assert entity.is_device_active is True
    assert api.central_boiler_manager.nb_active_device_for_boiler == 1
    assert api.central_boiler_manager.is_nb_active_active_for_boiler_exceeded is True

    entity.remove_thermostat()


async def test_central_boiler_restarts_activation_delay_after_demand_drops(hass: HomeAssistant):
    """A new heating demand must wait for the full activation delay."""
    manager = _build_template_boiler_manager(hass, "switch.boiler/switch.turn_on", "switch.boiler/switch.turn_off")
    manager._activation_delay_sec = 60
    manager._is_on = False
    manager.call_service = AsyncMock()
    first_timer = MagicMock()
    second_timer = MagicMock()

    with (
        patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock) as demand,
        patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False),
        patch("custom_components.versatile_thermostat.feature_central_boiler_manager.async_call_later", side_effect=[first_timer, second_timer]) as schedule,
    ):
        demand.return_value = True
        await manager.calculate_central_boiler_state(None)
        assert manager._call_later_handle is first_timer

        demand.return_value = False
        await manager.calculate_central_boiler_state(None)
        first_timer.assert_called_once_with()
        assert manager._call_later_handle is None

        demand.return_value = True
        await manager.calculate_central_boiler_state(None)
        assert schedule.call_count == 2
        assert manager._call_later_handle is second_timer
        manager.call_service.assert_not_called()


async def test_central_boiler_remembers_when_it_was_on(hass: HomeAssistant, freezer):
    """The periods when the boiler was on can be checked after it turned off and on again"""
    manager = _build_template_boiler_manager(hass, "switch.boiler/switch.turn_on", "switch.boiler/switch.turn_off")
    manager._is_on = False
    manager.call_service = AsyncMock()
    day = datetime(2024, 1, 1, tzinfo=timezone.utc)

    async def set_demand(demand: PropertyMock, at: timedelta, active: bool) -> None:
        freezer.move_to(day + at)
        demand.return_value = active
        await manager.calculate_central_boiler_state(None)

    with (
        patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock) as demand,
        patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False),
    ):
        await set_demand(demand, timedelta(hours=9, minutes=52), True)
        await set_demand(demand, timedelta(hours=10, minutes=39), False)
        await set_demand(demand, timedelta(hours=10, minutes=52), True)

        assert manager.was_on_between(day + timedelta(hours=9, minutes=49), day + timedelta(hours=10, minutes=11))
        assert not manager.was_on_between(day + timedelta(hours=10, minutes=40), day + timedelta(hours=10, minutes=50))
        assert manager.was_on_between(day + timedelta(hours=11), day + timedelta(hours=11, minutes=10))
        assert not manager.was_on_between(day + timedelta(hours=9), day + timedelta(hours=9, minutes=50))

        # The periods are forgotten after a day
        await set_demand(demand, timedelta(days=2), False)
        assert not manager.was_on_between(day + timedelta(hours=9, minutes=49), day + timedelta(hours=10, minutes=11))
        assert manager.was_on_between(day + timedelta(days=1, hours=23), day + timedelta(days=2))


async def test_central_boiler_cancel_delayed_activation(hass: HomeAssistant):
    """Test that call_service is NOT called when _activate_later finds the condition is no longer met.

    This test:
    1. Triggers activation scheduling (conditions TRUE) which captures the _activate_later callback
    2. Changes conditions to FALSE
    3. Calls the _activate_later callback directly
    4. Verifies that call_service was NOT called and the cancellation log appears
    """
    from custom_components.versatile_thermostat.feature_central_boiler_manager import FeatureCentralBoilerManager

    api_mock = MagicMock(**{"get_central_boiler_decider.return_value": None})
    manager = FeatureCentralBoilerManager(hass, api_mock)
    manager._name = "TestCentralBoilerManager"

    # Mock the central boiler entity to avoid AttributeError in send_vtherm_event
    boiler_entity_mock = MagicMock()
    boiler_entity_mock.entity_id = "binary_sensor.central_boiler"
    manager._central_boiler_entity = boiler_entity_mock

    entry_infos = {
        CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
        CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
        CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 1,
    }
    manager.post_init(entry_infos)

    manager.call_service = MagicMock(return_value=None)
    manager._is_ready = True
    manager._is_on = False
    _set_demand_sensors(manager)

    # Capture the _activate_later callback from async_call_later
    captured_callback: Callable = None

    def mock_async_call_later(hass_arg, delay, callback):
        nonlocal captured_callback
        captured_callback = callback
        return MagicMock()  # Return a handle

    # STEP 1: Trigger activation scheduling - condition is TRUE
    with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=True):
        with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
            with patch("custom_components.versatile_thermostat.feature_central_boiler_manager.async_call_later", side_effect=mock_async_call_later):
                await manager.calculate_central_boiler_state(None)

    # Verify the callback was captured
    assert captured_callback is not None, "async_call_later was not called - callback not captured"

    # STEP 2: Now conditions are FALSE - call the real _activate_later callback
    with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
        with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
            with patch("custom_components.versatile_thermostat.feature_central_boiler_manager._LOGGER.info") as mock_info:
                # Call the REAL _activate_later function
                await captured_callback(None)  # pylint: disable=not-callable

                # Verify the cancellation log was called
                mock_info.assert_called()
                call_args = str(mock_info.call_args_list[0])
                assert "central boiler delayed activation cancelled because condition is not valid anymore" in call_args

                # Verify that call_service was NOT called (this is the key assertion)
                manager.call_service.assert_not_called()

                # Verify boiler is still off
                assert manager._is_on is False


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_central_boiler_excludes_offline_climate(
    hass: HomeAssistant,
    init_central_config_with_boiler_fixture,
):
    """Test that an offline climate entity is NOT counted as active for boiler decisions.
    Issue #1890 - When a climate entity goes unavailable, is_device_active should return
    None instead of True, so it is excluded from the active device count.

    Steps:
    1. Create a VTherm with a climate underlying, used by central boiler
    2. Start heating - verify boiler turns on
    3. Set climate to unavailable - verify boiler turns off
    4. Set climate back online and heating - verify boiler turns on again
    """

    api = VersatileThermostatAPI.get_vtherm_api(hass)

    climate1 = MockClimate(hass, "climate1", "theClimate1")
    await register_mock_entity(hass, climate1, CLIMATE_DOMAIN)

    switch_pompe_chaudiere = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, switch_pompe_chaudiere, SWITCH_DOMAIN)
    assert switch_pompe_chaudiere.is_on is False

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 8,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [climate1.entity_id],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
        },
    )

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps=default_temperatures)
    assert entity

    api.central_boiler_manager._set_nb_active_device_threshold(1)

    nb_device_active_sensor = search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")
    assert nb_device_active_sensor is not None

    boiler_binary_sensor: CentralBoilerBinarySensor = search_entity(
        hass, "binary_sensor.central_configuration_central_boiler", "binary_sensor"
    )
    assert boiler_binary_sensor is not None

    tz = get_tz(hass)
    now: datetime = datetime.now(tz=tz)

    await send_temperature_change_event(entity, 10, now)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.COMFORT)

    # 1. Climate is heating - boiler should be ON
    climate1.set_hvac_mode(VThermHvacMode_HEAT)
    climate1.set_hvac_action(HVACAction.HEATING)
    climate1.async_write_ha_state()
    await asyncio.sleep(0.5)

    assert entity.device_actives == ["climate.climate1"]
    assert api.central_boiler_manager.nb_active_device_for_boiler == 1
    assert boiler_binary_sensor.state == STATE_ON

    # 2. Climate goes OFFLINE - boiler should turn OFF
    climate1.set_hvac_mode(STATE_UNAVAILABLE)
    climate1.async_write_ha_state()
    await asyncio.sleep(0.5)

    assert entity.device_actives == []
    assert api.central_boiler_manager.nb_active_device_for_boiler == 0
    assert boiler_binary_sensor.state == STATE_OFF

    # 3. Climate comes back online and heating - boiler should turn ON again
    climate1.set_hvac_mode(VThermHvacMode_HEAT)
    climate1.set_hvac_action(HVACAction.HEATING)
    climate1.async_write_ha_state()
    await asyncio.sleep(0.5)

    assert entity.device_actives == ["climate.climate1"]
    assert api.central_boiler_manager.nb_active_device_for_boiler == 1
    assert boiler_binary_sensor.state == STATE_ON

    entity.remove_thermostat()


async def test_central_boiler_keep_alive_disabled(hass: HomeAssistant):
    """Test that keep-alive is not activated when delay is 0"""
    from custom_components.versatile_thermostat.feature_central_boiler_manager import FeatureCentralBoilerManager

    api_mock = MagicMock(**{"get_central_boiler_decider.return_value": None})
    manager = FeatureCentralBoilerManager(hass, api_mock)
    manager._name = "TestCentralBoilerManager"

    # Mock the central boiler entity
    boiler_entity_mock = MagicMock()
    boiler_entity_mock.entity_id = "binary_sensor.central_boiler"
    manager._central_boiler_entity = boiler_entity_mock

    entry_infos = {
        CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
        CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
        CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 0,
        CONF_KEEP_ALIVE_BOILER_DELAY_SEC: 0,  # Keep-alive disabled
    }
    manager.post_init(entry_infos)

    assert manager._keep_alive_boiler_delay_sec == 0
    assert manager._time_interval_listener_cancel is None


async def test_central_boiler_keep_alive_enabled(hass: HomeAssistant):
    """Test that keep-alive works with configured delay"""
    from custom_components.versatile_thermostat.feature_central_boiler_manager import FeatureCentralBoilerManager

    api_mock = MagicMock(**{"get_central_boiler_decider.return_value": None})
    manager = FeatureCentralBoilerManager(hass, api_mock)
    manager._name = "TestCentralBoilerManager"

    # Mock the central boiler entity
    boiler_entity_mock = MagicMock()
    boiler_entity_mock.entity_id = "binary_sensor.central_boiler"
    manager._central_boiler_entity = boiler_entity_mock

    entry_infos = {
        CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
        CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
        CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 0,
        CONF_KEEP_ALIVE_BOILER_DELAY_SEC: 60,  # Keep-alive enabled with 60 seconds delay
    }
    manager.post_init(entry_infos)

    assert manager._keep_alive_boiler_delay_sec == 60
    assert manager._last_activated_service is None

    # Start listening to set up the keep-alive interval listener
    captured_listener_cancel = None

    def mock_async_track_time_interval(hass_arg, callback, interval):
        nonlocal captured_listener_cancel
        captured_listener_cancel = MagicMock(return_value=None)
        return captured_listener_cancel

    manager.call_service = MagicMock(return_value=None)
    manager._is_ready = True
    manager._is_on = False

    with patch("custom_components.versatile_thermostat.feature_central_boiler_manager.async_track_time_interval", side_effect=mock_async_track_time_interval):
        with patch("custom_components.versatile_thermostat.feature_central_boiler_manager.async_track_state_change_event", return_value=MagicMock()):
            await manager.start_listening()

    # Verify that the time interval listener was registered
    assert captured_listener_cancel is not None


async def test_central_boiler_keep_alive_resends_command(hass: HomeAssistant):
    """Test that keep-alive resends the last command periodically"""
    from custom_components.versatile_thermostat.feature_central_boiler_manager import FeatureCentralBoilerManager
    from unittest.mock import AsyncMock

    api_mock = MagicMock(**{"get_central_boiler_decider.return_value": None})
    manager = FeatureCentralBoilerManager(hass, api_mock)
    manager._name = "TestCentralBoilerManager"

    # Mock the central boiler entity
    boiler_entity_mock = MagicMock()
    boiler_entity_mock.entity_id = "binary_sensor.central_boiler"
    manager._central_boiler_entity = boiler_entity_mock

    entry_infos = {
        CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
        CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
        CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 0,
        CONF_KEEP_ALIVE_BOILER_DELAY_SEC: 60,
    }
    manager.post_init(entry_infos)

    # Mock call_service as an async mock
    manager.call_service = AsyncMock()
    manager._is_ready = True
    manager._is_on = True

    # Set up a last activated service (simulating a previous activation)
    manager._last_activated_service = {
        "service_domain": "switch",
        "service_name": "turn_on",
        "entity_id": "switch.boiler",
        "data": {},
    }

    # No delayed activation pending
    manager._call_later_handle = None

    # Call the keep-alive function
    await manager._keep_alive_boiler(None)

    # Verify that call_service was called with the last service
    manager.call_service.assert_called_once_with(manager._last_activated_service)


async def test_central_boiler_keep_alive_respects_delayed_activation(hass: HomeAssistant):
    """Test that keep-alive does not trigger during delayed activation"""
    from custom_components.versatile_thermostat.feature_central_boiler_manager import FeatureCentralBoilerManager

    api_mock = MagicMock(**{"get_central_boiler_decider.return_value": None})
    manager = FeatureCentralBoilerManager(hass, api_mock)
    manager._name = "TestCentralBoilerManager"

    # Mock the central boiler entity
    boiler_entity_mock = MagicMock()
    boiler_entity_mock.entity_id = "binary_sensor.central_boiler"
    manager._central_boiler_entity = boiler_entity_mock

    entry_infos = {
        CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
        CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
        CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 10,
        CONF_KEEP_ALIVE_BOILER_DELAY_SEC: 60,
    }
    manager.post_init(entry_infos)

    manager.call_service = MagicMock(return_value=None)
    manager._is_ready = True
    manager._is_on = False

    # Set up a last activated service
    manager._last_activated_service = {
        "service_domain": "switch",
        "service_name": "turn_on",
        "entity_id": "switch.boiler",
        "data": {},
    }

    # Simulate a delayed activation pending
    manager._call_later_handle = MagicMock()

    # Call the keep-alive function
    await manager._keep_alive_boiler(None)

    # Verify that call_service was NOT called (due to pending delayed activation)
    manager.call_service.assert_not_called()


def _set_demand_sensors(manager: FeatureCentralBoilerManager) -> None:
    """Give the manager demand sensors which have been calculated"""
    manager._nb_active_device_number_entity = MagicMock(native_value=0)
    manager._total_power_active_entity = MagicMock(native_value=0)


def _build_template_boiler_manager(hass: HomeAssistant, activation: str, deactivation: str):
    """Build a central boiler manager configured with the given services, with their targets available"""
    hass.states.async_set("climate.hc1", "heat")
    hass.states.async_set("switch.boiler", "off")
    manager = FeatureCentralBoilerManager(hass, MagicMock(**{"get_central_boiler_decider.return_value": None}))
    _set_demand_sensors(manager)
    manager._name = "TestCentralBoilerManager"
    boiler_entity_mock = MagicMock()
    boiler_entity_mock.entity_id = "binary_sensor.central_boiler"
    manager._central_boiler_entity = boiler_entity_mock
    manager.post_init(
        {
            CONF_CENTRAL_BOILER_ACTIVATION_SRV: activation,
            CONF_CENTRAL_BOILER_DEACTIVATION_SRV: deactivation,
            CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 0,
            CONF_KEEP_ALIVE_BOILER_DELAY_SEC: 60,
        }
    )
    manager._is_ready = True
    return manager


async def test_central_boiler_template_value_rendered_on_activation(hass: HomeAssistant):
    """The template of the activation command is rendered with its numeric result"""
    hass.states.async_set("sensor.test_boiler_temp", "20.5")
    manager = _build_template_boiler_manager(
        hass,
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.test_boiler_temp') | float + 1 }}",
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.test_boiler_temp') | float - 2 }}",
    )
    manager._is_on = False

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as mock_call:
        with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=True):
            with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
                await manager.calculate_central_boiler_state(None)

    mock_call.assert_called_once_with("climate", "set_temperature", service_data={"temperature": 21.5}, target={"entity_id": "climate.hc1"})
    assert manager._is_on is True


async def test_central_boiler_template_value_rendered_on_deactivation(hass: HomeAssistant):
    """The template of the deactivation command is rendered with its numeric result"""
    hass.states.async_set("sensor.test_boiler_temp", "20.5")
    manager = _build_template_boiler_manager(
        hass,
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.test_boiler_temp') | float + 1 }}",
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.test_boiler_temp') | float - 2 }}",
    )
    manager._is_on = True

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as mock_call:
        with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
            with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
                await manager.calculate_central_boiler_state(None)

    mock_call.assert_called_once_with("climate", "set_temperature", service_data={"temperature": 18.5}, target={"entity_id": "climate.hc1"})
    assert manager._is_on is False


async def test_central_boiler_template_rerendered_on_keep_alive(hass: HomeAssistant):
    """The keep-alive re-sends the re-rendered value, not the one of the first render"""
    hass.states.async_set("sensor.test_boiler_temp", "20")
    manager = _build_template_boiler_manager(
        hass,
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.test_boiler_temp') | float + 1 }}",
        "switch.boiler/switch.turn_off",
    )
    manager._is_on = False

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as mock_call:
        with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=True):
            with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
                await manager.calculate_central_boiler_state(None)

        assert mock_call.call_args.kwargs["service_data"] == {"temperature": 21}

        hass.states.async_set("sensor.test_boiler_temp", "22.5")
        await manager._keep_alive_boiler(None)

        assert mock_call.call_count == 2
        assert mock_call.call_args.kwargs["service_data"] == {"temperature": 23.5}


async def test_central_boiler_template_render_error_raises(hass: HomeAssistant):
    """A template which cannot be rendered raises and does not call the service"""
    manager = _build_template_boiler_manager(
        hass,
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.missing') | float }}",
        "switch.boiler/switch.turn_off",
    )

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as mock_call:
        with pytest.raises(HomeAssistantError, match="cannot render central boiler template"):
            await manager.call_service(manager._service_activate)

    mock_call.assert_not_called()


async def test_central_boiler_template_render_error_on_activation_keeps_state(hass: HomeAssistant):
    """A rendering failure on activation does not turn the boiler on, and the activation is retried on the next calculation"""
    manager = _build_template_boiler_manager(
        hass,
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.test_boiler_temp') | float + 1 }}",
        "switch.boiler/switch.turn_off",
    )
    manager._is_on = False

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as mock_call, patch(
        "custom_components.versatile_thermostat.feature_central_boiler_manager.send_vtherm_event"
    ) as mock_event:
        with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=True):
            with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
                # sensor.test_boiler_temp does not exist: the template cannot be rendered
                await manager.calculate_central_boiler_state(None)

                mock_call.assert_not_called()
                mock_event.assert_not_called()
                assert manager._is_on is False
                assert manager._last_activated_service is None

                # the sensor is now available: the activation is retried
                hass.states.async_set("sensor.test_boiler_temp", "20")
                await manager.calculate_central_boiler_state(None)

    mock_call.assert_called_once_with("climate", "set_temperature", service_data={"temperature": 21}, target={"entity_id": "climate.hc1"})
    assert manager._is_on is True
    assert manager._last_activated_service == manager._service_activate
    mock_event.assert_called_once()
    assert mock_event.call_args.kwargs["data"] == {"central_boiler": True}


async def test_central_boiler_template_render_error_on_deactivation_keeps_state(hass: HomeAssistant):
    """A rendering failure on deactivation does not turn the boiler off"""
    manager = _build_template_boiler_manager(
        hass,
        "switch.boiler/switch.turn_on",
        "climate.hc1/climate.set_temperature/temperature:{{ states('sensor.test_boiler_temp') | float - 2 }}",
    )
    manager._is_on = True
    manager._last_activated_service = manager._service_activate

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as mock_call, patch(
        "custom_components.versatile_thermostat.feature_central_boiler_manager.send_vtherm_event"
    ) as mock_event:
        with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
            with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
                await manager.calculate_central_boiler_state(None)

    mock_call.assert_not_called()
    mock_event.assert_not_called()
    assert manager._is_on is True
    assert manager._last_activated_service == manager._service_activate


async def test_central_boiler_block_template_rendered(hass: HomeAssistant):
    """A block-only template ({% ... %}) is rendered too"""
    hass.states.async_set("input_boolean.test_boiler_eco", "on")
    manager = _build_template_boiler_manager(
        hass,
        "climate.hc1/climate.set_temperature/temperature:{% if is_state('input_boolean.test_boiler_eco', 'on') %}18{% else %}21{% endif %}",
        "switch.boiler/switch.turn_off",
    )
    manager._is_on = False

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as mock_call:
        with patch.object(type(manager), "is_nb_active_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=True):
            with patch.object(type(manager), "is_total_power_active_for_boiler_exceeded", new_callable=PropertyMock, return_value=False):
                await manager.calculate_central_boiler_state(None)

    mock_call.assert_called_once_with("climate", "set_temperature", service_data={"temperature": 18}, target={"entity_id": "climate.hc1"})
    assert manager._is_on is True
