# pylint: disable=protected-access, unused-argument, line-too-long
"""Entity id changes: Home Assistant changes the entity_id of VTherm entities in place."""

import importlib
from datetime import datetime, timedelta
import inspect
import pkgutil

from homeassistant.helpers import entity as ha_entity
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

import custom_components.versatile_thermostat as vtherm_package
from custom_components.versatile_thermostat.sensor import (
    EMATemperatureSensor,
    NbActiveDeviceForBoilerSensor,
)
from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .const import *  # pylint: disable=wildcard-import, unused-wildcard-import


def _vtherm_entity_classes() -> list[type]:
    """Return every entity class defined by the integration."""
    classes: set[type] = set()
    for module_info in pkgutil.walk_packages(vtherm_package.__path__, f"{vtherm_package.__name__}."):
        module = importlib.import_module(module_info.name)
        for _, member in inspect.getmembers(module, inspect.isclass):
            if issubclass(member, ha_entity.Entity) and member.__module__.startswith(vtherm_package.__name__):
                classes.add(member)
    return sorted(classes, key=lambda cls: cls.__qualname__)


def test_every_entity_class_is_renamed_in_place():
    """No entity class of the integration is removed and re-added on an entity_id change."""
    requires_readd = getattr(ha_entity, "_entity_class_requires_readd", None)
    if requires_readd is None:
        pytest.skip("Home Assistant changes every entity_id in place")

    classes = _vtherm_entity_classes()
    assert classes
    assert [cls.__qualname__ for cls in classes if requires_readd(cls)] == []


def _rename(hass: HomeAssistant, entity_id: str, new_entity_id: str) -> None:
    """Change an entity_id through the entity registry, as the user does in the UI."""
    er.async_get(hass).async_update_entity(entity_id, new_entity_id=new_entity_id)


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_renamed_thermostat_keeps_its_underlying_and_companion_listeners(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """A renamed over_climate thermostat keeps following its underlying climate and feeding its sensors."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    underlying = await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.OFF,
    )

    with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert entity.is_ready

    ema_sensor = next(
        sensor
        for sensor in hass.data["sensor"].entities
        if isinstance(sensor, EMATemperatureSensor) and sensor.my_climate is entity
    )
    # A sensor added before its thermostat looks for it again one second later
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    assert ema_sensor._cancel_climate_listeners

    _rename(hass, "climate.theoverclimatemockname", "climate.renamed_thermostat")
    await hass.async_block_till_done()

    # Same thermostat object, changed in place: nothing was stopped
    assert search_entity(hass, "climate.renamed_thermostat", CLIMATE_DOMAIN) is entity
    assert entity.is_removed is False
    assert hass.states.get("climate.theoverclimatemockname") is None
    assert hass.states.get("climate.renamed_thermostat") is not None

    # A state change of the underlying climate still reaches the thermostat
    under = entity.underlying_entities[0]
    hass.states.async_set(underlying.entity_id, HVACMode.HEAT, {"hvac_action": HVACAction.HEATING})
    await hass.async_block_till_done()
    assert under._state_manager.get_state(underlying.entity_id).state == HVACMode.HEAT

    # A state change of the renamed thermostat still reaches its sensors
    await send_temperature_change_event(entity, 15.5, datetime.now(tz=get_tz(hass)))
    entity.async_write_ha_state()
    await hass.async_block_till_done()
    assert ema_sensor.native_value == entity.ema_temperature

    entity.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_central_boiler_follows_renamed_entities(
    hass: HomeAssistant,
    init_central_config_with_boiler_fixture,
    fake_underlying_switch,
):
    """The central boiler is still driven after its thermostat and its sensor are renamed."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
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
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [fake_underlying_switch.entity_id],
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
    entity = await create_thermostat(hass, entry, "climate.theoverswitchmockname", temps=default_temperatures)
    api.central_boiler_manager._set_nb_active_device_threshold(1)
    api.central_boiler_manager._set_total_power_active_threshold(1000)
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 0)

    nb_active_sensor = search_entity(hass, "sensor.central_configuration_number_of_active_devices_for_boiler", "sensor")
    assert isinstance(nb_active_sensor, NbActiveDeviceForBoilerSensor)

    # Rename the thermostat (counted by the boiler sensors) and the sensor (watched by the boiler manager)
    _rename(hass, "climate.theoverswitchmockname", "climate.renamed_heater")
    _rename(hass, nb_active_sensor.entity_id, "sensor.renamed_active_devices_for_boiler")
    await hass.async_block_till_done()
    assert nb_active_sensor.entity_id == "sensor.renamed_active_devices_for_boiler"
    # The boiler manager listens to the new entity_id of its sensor
    assert "sensor.renamed_active_devices_for_boiler" in api.central_boiler_manager._all_boiler_entities

    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)
    now = datetime.now(tz=get_tz(hass))
    await send_ext_temperature_change_event(entity, 19, now)
    await entity.cycle_scheduler.cancel_cycle()
    await send_temperature_change_event(entity, 10, now + timedelta(minutes=1))

    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.HEATING)
    await wait_for_local_condition(lambda: api.central_boiler_manager.nb_active_device_for_boiler == 1)
    # The total power is only computed from the state changes of the renamed thermostat
    await wait_for_local_condition(lambda: (api.central_boiler_manager.total_power_active_for_boiler or 0) > 0)
    await wait_for_local_condition(lambda: switch_pompe_chaudiere.is_on)
    assert switch_pompe_chaudiere.is_on

    entity.remove_thermostat()
