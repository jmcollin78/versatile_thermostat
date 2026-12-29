# pylint: disable=protected-access, unused-argument, line-too-long
""" Test the Central Power management """
import asyncio
from unittest.mock import patch, AsyncMock, MagicMock, PropertyMock
from datetime import datetime, timedelta
import logging
from typing import Callable

from homeassistant.const import UnitOfPower

from custom_components.versatile_thermostat.feature_power_manager import (
    FeaturePowerManager,
)
from custom_components.versatile_thermostat.feature_central_power_manager import (
    FeatureCentralPowerManager,
    MIN_DTEMP_SECS,
)

from custom_components.versatile_thermostat.thermostat_switch import (
    ThermostatOverSwitch,
)
from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

logging.getLogger().setLevel(logging.DEBUG)


@pytest.mark.parametrize(
    "unit, expected_watts",
    [
        (POWER_UNIT_WATT, 2.0),
        (UnitOfPower.WATT, 2.0),
        (POWER_UNIT_KILO_WATT, 2000.0),
        (UnitOfPower.KILO_WATT, 2000.0),
    ],
)
async def test_power_unit_conversion_accepts_selector_keys_and_ha_units(
    hass: HomeAssistant,
    unit,
    expected_watts,
):
    """Both internal selector keys and HA units must use the same conversion."""
    central_power_manager = FeatureCentralPowerManager(hass, MagicMock())

    assert central_power_manager.to_watts(2.0, unit) == expected_watts
    assert central_power_manager.from_watts(expected_watts, unit) == 2.0


async def test_central_power_unit_auto_recognizes_ha_sensor_unit(
    hass: HomeAssistant,
):
    """Auto mode must normalize the unit exposed by a Home Assistant sensor."""
    central_power_manager = FeatureCentralPowerManager(hass, MagicMock())
    central_power_manager._power_unit_config = POWER_UNIT_AUTO
    central_power_manager._power_sensor_entity_id = "sensor.power"
    hass.states.async_set(
        "sensor.power",
        "2",
        {"unit_of_measurement": UnitOfPower.KILO_WATT},
    )

    assert central_power_manager._resolve_sensor_unit("sensor.power") == POWER_UNIT_KILO_WATT
    assert central_power_manager.power_unit == UnitOfPower.KILO_WATT


@pytest.mark.parametrize(
    "entity_id, attributes",
    [
        ("sensor.missing", None),
        ("sensor.invalid", {}),
        ("sensor.invalid", {"unit_of_measurement": "VA"}),
    ],
)
async def test_central_power_unit_auto_falls_back_to_watt(
    hass: HomeAssistant,
    entity_id,
    attributes,
):
    """Auto mode falls back to W when the sensor unit is missing or invalid."""
    central_power_manager = FeatureCentralPowerManager(hass, MagicMock())
    central_power_manager._power_unit_config = POWER_UNIT_AUTO
    central_power_manager._power_sensor_entity_id = entity_id
    if attributes is not None:
        hass.states.async_set(entity_id, "2", attributes)

    assert central_power_manager._resolve_sensor_unit(entity_id) == POWER_UNIT_WATT
    assert central_power_manager.power_unit == UnitOfPower.WATT


async def test_central_power_unit_auto_recognizes_max_power_sensor_unit(
    hass: HomeAssistant,
):
    """Auto mode also normalizes the unit exposed by the maximum power sensor."""
    central_power_manager = FeatureCentralPowerManager(hass, MagicMock())
    central_power_manager._power_unit_config = POWER_UNIT_AUTO
    hass.states.async_set(
        "sensor.max_power",
        "3",
        {"unit_of_measurement": UnitOfPower.KILO_WATT},
    )

    assert central_power_manager._resolve_sensor_unit("sensor.max_power") == POWER_UNIT_KILO_WATT
    assert central_power_manager.to_watts(3.0, central_power_manager._resolve_sensor_unit("sensor.max_power")) == 3000.0


@pytest.mark.parametrize(
    "use_power_feature, power_entity_id, max_power_entity_id, power_temp, is_configured",
    [
        (True, "sensor.power_id", "sensor.max_power_id", 13, True),
        (True, None, "sensor.max_power_id", 13, False),
        (True, "sensor.power_id", None, 13, False),
        (True, "sensor.power_id", "sensor.max_power_id", None, False),
        (False, "sensor.power_id", "sensor.max_power_id", 13, False),
    ],
)
async def test_central_power_manager_init(
    hass: HomeAssistant,
    use_power_feature,
    power_entity_id,
    max_power_entity_id,
    power_temp,
    is_configured,
):
    """Test creation and post_init of the Central Power Manager"""
    vtherm_api: VersatileThermostatAPI = MagicMock(spec=VersatileThermostatAPI)
    central_power_manager = FeatureCentralPowerManager(hass, vtherm_api)

    assert central_power_manager.is_configured is False
    assert central_power_manager.current_max_power is None
    assert central_power_manager.current_power is None
    assert central_power_manager.power_temperature is None
    assert central_power_manager.name == "centralPowerManager"

    # 2. post_init
    central_power_manager.post_init(
        {
            CONF_POWER_SENSOR: power_entity_id,
            CONF_MAX_POWER_SENSOR: max_power_entity_id,
            CONF_USE_POWER_FEATURE: use_power_feature,
            CONF_PRESET_POWER: power_temp,
        }
    )

    assert central_power_manager.is_configured == is_configured
    assert central_power_manager.current_max_power is None
    assert central_power_manager.current_power is None
    assert central_power_manager.power_temperature == power_temp

    # 3. start listening
    await central_power_manager.start_listening()
    assert len(central_power_manager._active_listener) == (2 if is_configured else 0)

    # 4. stop listening
    central_power_manager.stop_listening()
    assert len(central_power_manager._active_listener) == 0


@pytest.mark.parametrize(
    "vtherm_configs, results",
    [
        # simple sort
        (
            [
                {
                    "name": "vtherm1",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 13,
                    "target_temperature": 12,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm2",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 18,
                    "target_temperature": 12,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm3",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 12,
                    "target_temperature": 18,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
            ],
            ["vtherm2", "vtherm1", "vtherm3"],
        ),
        # Ignore power not configured and not on
        (
            [
                {
                    "name": "vtherm1",
                    "is_configured": False,
                    "is_on": True,
                    "current_temperature": 13,
                    "target_temperature": 12,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm2",
                    "is_configured": True,
                    "is_on": False,
                    "current_temperature": 18,
                    "target_temperature": 12,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm3",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 12,
                    "target_temperature": 18,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
            ],
            ["vtherm3"],
        ),
        # None current_temperature are in last
        (
            [
                {
                    "name": "vtherm1",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 13,
                    "target_temperature": 12,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm2",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": None,
                    "target_temperature": 12,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm3",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 12,
                    "target_temperature": 18,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
            ],
            ["vtherm1", "vtherm3", "vtherm2"],
        ),
        # None target_temperature are in last
        (
            [
                {
                    "name": "vtherm1",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 13,
                    "target_temperature": 12,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm2",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 18,
                    "target_temperature": None,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
                {
                    "name": "vtherm3",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 12,
                    "target_temperature": 18,
                    "requested_target_temp": 18,
                    "is_overpowering_detected": False,
                },
            ],
            ["vtherm1", "vtherm3", "vtherm2"],
        ),
        # simple sort with overpowering detected
        (
            [
                {
                    "name": "vtherm1",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 13,
                    # "target_temperature": 12,
                    "requested_target_temp": 21,
                    "is_overpowering_detected": True,
                },
                {
                    "name": "vtherm2",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 18,
                    # "target_temperature": 12,
                    "requested_target_temp": 17,
                    "is_overpowering_detected": True,
                },
                {
                    "name": "vtherm3",
                    "is_configured": True,
                    "is_on": True,
                    "current_temperature": 12,
                    # "target_temperature": 18,
                    "requested_target_temp": 16,
                    "is_overpowering_detected": True,
                },
            ],
            ["vtherm2", "vtherm3", "vtherm1"],
        ),
    ],
)
async def test_central_power_manageer_find_vtherms(
    hass: HomeAssistant, vtherm_configs, results
):
    """Test the find_all_vtherm_with_power_management_sorted_by_dtemp"""
    vtherm_api: VersatileThermostatAPI = MagicMock(spec=VersatileThermostatAPI)
    central_power_manager = FeatureCentralPowerManager(hass, vtherm_api)

    vtherms = []
    for vtherm_config in vtherm_configs:
        vtherm = MagicMock(spec=BaseThermostat)
        vtherm.name = vtherm_config.get("name")
        vtherm.is_on = vtherm_config.get("is_on")
        vtherm.current_temperature = vtherm_config.get("current_temperature")
        vtherm.target_temperature = vtherm_config.get("target_temperature")
        vtherm.requested_state = VThermState(VThermHvacMode_HEAT, vtherm_config.get("requested_target_temp"), VThermPreset.COMFORT)
        vtherm.power_manager.is_configured = vtherm_config.get("is_configured")
        vtherm.power_manager.is_overpowering_detected = vtherm_config.get("is_overpowering_detected")
        vtherms.append(vtherm)

    with patch(
        "custom_components.versatile_thermostat.feature_central_power_manager.FeatureCentralPowerManager.get_climate_components_entities",
        return_value=vtherms,
    ):
        vtherm_sorted = (
            central_power_manager.find_all_vtherm_with_power_management_sorted_by_dtemp()
        )

        # extract results
        vtherm_results = [vtherm.name for vtherm in vtherm_sorted]

        assert vtherm_results == results


@pytest.mark.parametrize(
    "current_power, current_max_power, vtherm_configs, expected_results",
    [
        # simple nominal test (initialize overpowering state in VTherm)
        (
            1000,
            5000,
            [
                {
                    "name": "vtherm1",
                    "device_power": 100,
                    "is_device_active": False,
                    "is_over_climate": False,
                    "nb_underlying_entities": 1,
                    "on_percent": 0,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_UNKNOWN,
                },
                {
                    "name": "vtherm2",
                    "device_power": 10000,
                    "is_device_active": True,
                    "is_over_climate": False,
                    "nb_underlying_entities": 4,
                    "on_percent": 100,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_UNKNOWN,
                },
                {
                    "name": "vtherm3",
                    "device_power": 5000,
                    "is_device_active": True,
                    "is_over_climate": True,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_UNKNOWN,
                },
                {"name": "vtherm4", "device_power": 1000, "is_device_active": True, "is_over_climate": True, "is_overpowering_detected": False, "overpowering_state": STATE_OFF},
            ],
            # init vtherm1 to False
            {"vtherm3": False, "vtherm2": False, "vtherm1": False},
        ),
        # Un-shedding only (will be taken in reverse order)
        (
            1000,
            2000,
            [
                # should be not unshedded (too much power will be added)
                {
                    "name": "vtherm1",
                    "device_power": 800,
                    "is_device_active": False,
                    "is_over_climate": False,
                    "nb_underlying_entities": 1,
                    "on_percent": 1,
                    "is_overpowering_detected": True,
                    "overpowering_state": STATE_ON,
                },
                # already stay unshedded cause already unshedded
                {
                    "name": "vtherm2",
                    "device_power": 100,
                    "is_device_active": True,
                    "is_over_climate": True,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_OFF,
                },
                # should be unshedded
                {
                    "name": "vtherm3",
                    "device_power": 200,
                    "is_device_active": False,
                    "is_over_climate": True,
                    "is_overpowering_detected": True,
                    "overpowering_state": STATE_ON,
                },
                # should be unshedded
                {
                    "name": "vtherm4",
                    "device_power": 300,
                    "is_device_active": False,
                    "is_over_climate": False,
                    "nb_underlying_entities": 1,
                    "on_percent": 1,
                    "is_overpowering_detected": True,
                    "overpowering_state": STATE_ON,
                },
            ],
            {"vtherm4": False, "vtherm3": False},
        ),
        # Shedding
        (
            2000,
            1000,
            [
                # should be overpowering
                {
                    "name": "vtherm1",
                    "device_power": 300,
                    "is_device_active": True,
                    "is_over_climate": False,
                    "nb_underlying_entities": 1,
                    "on_percent": 1,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_OFF,
                },
                # should be overpowering with many underlmying entities
                {
                    "name": "vtherm2",
                    "device_power": 400,
                    "is_device_active": True,
                    "is_over_climate": False,
                    "nb_underlying_entities": 4,
                    "on_percent": 0.1,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_UNKNOWN,
                },
                # over_climate should be overpowering
                {
                    "name": "vtherm3",
                    "device_power": 100,
                    "is_device_active": True,
                    "is_over_climate": True,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_OFF,
                },
                # should pass cause not active
                {
                    "name": "vtherm4",
                    "device_power": 800,
                    "is_device_active": False,
                    "is_over_climate": False,
                    "nb_underlying_entities": 1,
                    "on_percent": 1,
                    "is_overpowering_detected": False,
                },
                # should be not overpowering (already overpowering)
                {
                    "name": "vtherm5",
                    "device_power": 400,
                    "is_device_active": True,
                    "is_over_climate": False,
                    "nb_underlying_entities": 4,
                    "on_percent": 0.1,
                    "is_overpowering_detected": True,
                    "overpowering_state": STATE_ON,
                },
                # should be overpowering with many underluying entities
                {
                    "name": "vtherm6",
                    "device_power": 400,
                    "is_device_active": True,
                    "is_over_climate": False,
                    "nb_underlying_entities": 4,
                    "on_percent": 0.1,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_UNKNOWN,
                },
                # should not be overpowering (we have enough)
                {
                    "name": "vtherm7",
                    "device_power": 1000,
                    "is_device_active": True,
                    "is_over_climate": True,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_UNKNOWN,
                },
            ],
            {"vtherm1": True, "vtherm2": True, "vtherm3": True, "vtherm6": True},
        ),
        # A sleeping direct-valve thermostat cannot be counted as shedding gain.
        (
            5000,
            4000,
            [
                {
                    "name": "sleeping_valve",
                    "device_power": 1000,
                    "is_device_active": True,
                    "is_over_climate": True,
                    "have_valve_regulation": True,
                    "is_sleeping": True,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_OFF,
                },
                {
                    "name": "heating_valve",
                    "device_power": 1000,
                    "is_device_active": True,
                    "is_over_valve": True,
                    "is_sleeping": False,
                    "is_overpowering_detected": False,
                    "overpowering_state": STATE_OFF,
                },
            ],
            {"heating_valve": True},
        ),
    ],
)
# @pytest.mark.skip
async def test_central_power_manageer_calculate_shedding(
    hass: HomeAssistant,
    current_power,
    current_max_power,
    vtherm_configs,
    expected_results,
):
    """Test the calculate_shedding of the CentralPowerManager"""
    vtherm_api: VersatileThermostatAPI = MagicMock(spec=VersatileThermostatAPI)
    central_power_manager = FeatureCentralPowerManager(hass, vtherm_api)

    registered_calls = {}

    def register_call(vtherm, overpowering):
        """Register a call to set_overpowering"""
        registered_calls.update({vtherm.name: overpowering})

    vtherms = []
    for vtherm_config in vtherm_configs:
        vtherm = MagicMock(spec=BaseThermostat)
        vtherm.name = vtherm_config.get("name")
        vtherm.is_device_active = vtherm_config.get("is_device_active")
        vtherm.is_over_climate = vtherm_config.get("is_over_climate")
        vtherm.is_over_valve = vtherm_config.get("is_over_valve", False)
        vtherm.have_valve_regulation = vtherm_config.get(
            "have_valve_regulation", False
        )
        vtherm.is_sleeping = vtherm_config.get("is_sleeping", False)
        vtherm.nb_underlying_entities = vtherm_config.get("nb_underlying_entities")
        if not vtherm_config.get("is_over_climate"):
            vtherm.proportional_algorithm = MagicMock()
            vtherm.on_percent = vtherm.proportional_algorithm.on_percent = vtherm_config.get("on_percent")
        else:
            vtherm.on_percent = None
            vtherm.proportional_algorithm = None

        vtherm.power_manager = MagicMock(spec=FeaturePowerManager)
        vtherm.power_manager._vtherm = vtherm

        vtherm.power_manager.is_overpowering_detected = vtherm_config.get(
            "is_overpowering_detected"
        )
        vtherm.power_manager.device_power = vtherm_config.get("device_power")
        vtherm.power_manager.overpowering_state = vtherm_config.get("overpowering_state")

        async def mock_set_overpowering(
            overpowering, power_consumption_max=0, v=vtherm
        ):
            register_call(v, overpowering)

        vtherm.power_manager.set_overpowering = mock_set_overpowering

        vtherms.append(vtherm)

    # fmt:off
    with patch("custom_components.versatile_thermostat.feature_central_power_manager.FeatureCentralPowerManager.find_all_vtherm_with_power_management_sorted_by_dtemp", return_value=vtherms), \
        patch("custom_components.versatile_thermostat.feature_central_power_manager.FeatureCentralPowerManager.current_max_power", new_callable=PropertyMock, return_value=current_max_power), \
        patch("custom_components.versatile_thermostat.feature_central_power_manager.FeatureCentralPowerManager.current_power", new_callable=PropertyMock, return_value=current_power), \
        patch("custom_components.versatile_thermostat.feature_central_power_manager.FeatureCentralPowerManager.is_configured", new_callable=PropertyMock, return_value=True):
    # fmt:on

        await central_power_manager.calculate_shedding()

        # Check registered calls
        assert registered_calls == expected_results


class SheddingSchedulerSpy:
    """Capture the delayed shedding calculation instead of waiting for it.

    The central power manager programs its calculation MIN_DTEMP_SECS later so
    that a burst of power changes produces a single calculation. Tests cannot
    wait that long, so the scheduling is captured and replayed on demand.
    """

    def __init__(self):
        """Init the spy"""
        self.captured: list[tuple[timedelta, Callable]] = []

    def __call__(self, hass, delay, action):
        """Record the scheduling and return a cancellable no-op"""
        self.captured.append((delay, action))
        return lambda: None

    async def run_pending(self):
        """Run the captured calculation like the timer would do"""
        assert self.captured, "no shedding calculation has been scheduled"
        _, action = self.captured.pop(0)
        await action(None)


async def _init_central_power_manager(hass):
    """Create a configured and listening central power manager"""
    vtherm_api: VersatileThermostatAPI = MagicMock(spec=VersatileThermostatAPI)
    central_power_manager = FeatureCentralPowerManager(hass, vtherm_api)

    assert central_power_manager.current_power is None
    assert central_power_manager.power_temperature is None
    assert central_power_manager.name == "centralPowerManager"

    central_power_manager.post_init(
        {
            CONF_POWER_SENSOR: "sensor.power_entity_id",
            CONF_MAX_POWER_SENSOR: "sensor.max_power_entity_id",
            CONF_USE_POWER_FEATURE: True,
            CONF_PRESET_POWER: 13,
        }
    )

    assert central_power_manager.is_configured is True
    assert central_power_manager.current_max_power is None
    assert central_power_manager.current_power is None
    assert central_power_manager.power_temperature == 13

    await central_power_manager.start_listening()
    assert len(central_power_manager._active_listener) == 2

    return central_power_manager


@pytest.mark.parametrize(
    "value, expected_power",
    [
        (1000, 1000),
        (None, None),
        (STATE_UNAVAILABLE, None),
        (STATE_UNKNOWN, None),
    ],
)
async def test_central_power_manager_power_event(
    hass: HomeAssistant, value, expected_power
):
    """A power sensor event stores the power and schedules one calculation.

    A valid numeric value drops the started vtherm reservations and schedules a
    single calculation, whatever the number of events received while it is
    pending. An unavailable value changes nothing.
    """
    central_power_manager = await _init_central_power_manager(hass)
    scheduler = SheddingSchedulerSpy()

    # fmt:off
    with patch("custom_components.versatile_thermostat.feature_central_power_manager.async_call_later", new=scheduler), \
         patch("custom_components.versatile_thermostat.feature_central_power_manager.FeatureCentralPowerManager.calculate_shedding", new_callable=AsyncMock) as mock_calculate_shedding:
    # fmt:on
        central_power_manager._started_vtherm_total_power_by_id = {
            "climate.the_vtherm": 500
        }

        hass.states.async_set("sensor.power_entity_id", value)
        await hass.async_block_till_done()

        assert central_power_manager.current_power == expected_power
        # the power handler drops the reservations whatever the received value
        assert central_power_manager._started_vtherm_total_power_by_id == {}

        if expected_power is None:
            assert scheduler.captured == []
            assert mock_calculate_shedding.call_count == 0
            return

        assert len(scheduler.captured) == 1
        assert scheduler.captured[0][0] == timedelta(seconds=MIN_DTEMP_SECS)

        # a change received before the calculation does not schedule another one
        hass.states.async_set("sensor.power_entity_id", expected_power + 500)
        await hass.async_block_till_done()
        assert len(scheduler.captured) == 1
        assert mock_calculate_shedding.call_count == 0

        await scheduler.run_pending()
        assert mock_calculate_shedding.call_count == 1
        # the timer slot is released so that a new change schedules a new one
        assert central_power_manager._cancel_calculate_shedding_call is None

        hass.states.async_set("sensor.power_entity_id", expected_power + 1000)
        await hass.async_block_till_done()
        assert len(scheduler.captured) == 1


@pytest.mark.parametrize(
    "value, expected_max_power",
    [
        (1000, 1000),
        (None, None),
        (STATE_UNAVAILABLE, None),
        (STATE_UNKNOWN, None),
    ],
)
async def test_central_power_manager_max_power_event(
    hass: HomeAssistant, value, expected_max_power
):
    """A max power sensor event stores the maximum power and schedules a calculation.

    Unlike the power handler, the max power handler keeps the started vtherm
    reservations because the consumption did not change.
    """
    central_power_manager = await _init_central_power_manager(hass)
    scheduler = SheddingSchedulerSpy()

    # fmt:off
    with patch("custom_components.versatile_thermostat.feature_central_power_manager.async_call_later", new=scheduler), \
         patch("custom_components.versatile_thermostat.feature_central_power_manager.FeatureCentralPowerManager.calculate_shedding", new_callable=AsyncMock) as mock_calculate_shedding:
    # fmt:on
        reservations = {"climate.the_vtherm": 500}
        central_power_manager._started_vtherm_total_power_by_id = dict(reservations)

        hass.states.async_set("sensor.max_power_entity_id", value)
        await hass.async_block_till_done()

        assert central_power_manager.current_max_power == expected_max_power
        assert central_power_manager.current_power is None
        assert central_power_manager._started_vtherm_total_power_by_id == reservations

        if expected_max_power is None:
            assert scheduler.captured == []
            assert mock_calculate_shedding.call_count == 0
            return

        assert len(scheduler.captured) == 1
        assert scheduler.captured[0][0] == timedelta(seconds=MIN_DTEMP_SECS)

        # a change received before the calculation does not schedule another one
        hass.states.async_set("sensor.max_power_entity_id", expected_max_power + 500)
        await hass.async_block_till_done()
        assert len(scheduler.captured) == 1
        assert mock_calculate_shedding.call_count == 0

        await scheduler.run_pending()
        assert mock_calculate_shedding.call_count == 1
        assert central_power_manager._cancel_calculate_shedding_call is None


async def test_central_power_manager_start_vtherm_power(
    hass: HomeAssistant,
    init_central_power_manager,
    fake_underlying_switch: MockSwitch,
    fake_underlying_climate: MockClimate,
    fake_temp_sensor: MockTemperatureSensor,
    fake_ext_temp_sensor: MockTemperatureSensor,
):
    """Tests the central power start VTherm power. The objective is to starts VTherm until the power max is exceeded"""

    temps = {
        "eco": 17,
        "comfort": 18,
        "boost": 19,
    }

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
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: True,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_DEVICE_POWER: 1000,
            CONF_PRESET_POWER: 12,
        },
    )

    entity: ThermostatOverSwitch = await create_thermostat(hass, entry, "climate.theoverswitchmockname", temps)
    assert entity

    now: datetime = NowClass.get_now(hass)
    VersatileThermostatAPI.get_vtherm_api()._set_now(now)

    central_power_manager = VersatileThermostatAPI.get_vtherm_api().central_power_manager
    assert central_power_manager

    side_effects = SideEffects(
        {
            "sensor.the_power_sensor": State("sensor.the_power_sensor", 1000),
            "sensor.the_max_power_sensor": State("sensor.the_max_power_sensor", 2100),
        },
        State("unknown.entity_id", "unknown"),
    )

    # 1. Make the heater heats
    # fmt: off
    with patch("homeassistant.core.StateMachine.get", side_effect=side_effects.get_side_effects()):
    # fmt: on
        # make the heater heats
        await send_power_change_event(entity, 1000, now)
        await send_max_power_change_event(entity, 2100, now)

        fake_temp_sensor.set_native_value(15)
        fake_ext_temp_sensor.set_native_value(1)
        await hass.async_block_till_done()
        #await send_temperature_change_event(entity, 15, now)
        #await send_ext_temperature_change_event(entity, 1, now)

        await entity.async_set_preset_mode(VThermPreset.BOOST)
        assert entity.preset_mode == VThermPreset.BOOST
        # it is off because the power and max power are set due to patch and side effects above.
        assert entity.power_manager.overpowering_state is STATE_OFF
        assert entity.target_temperature == 19
        await hass.async_block_till_done()

        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT

        await hass.async_block_till_done()

        # the power of Vtherm should have been added
        await wait_for_local_condition(lambda: central_power_manager.started_vtherm_total_power == 1000)

    # 2. Check that another heater cannot heat
    entry2 = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName2",
        unique_id="uniqueId2",
        data={
            CONF_NAME: "TheOverClimateMockName2",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: True,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_DEVICE_POWER: 150,
            CONF_PRESET_POWER: 12,
        },
    )

    entity2: ThermostatOverClimate = await create_thermostat(hass, entry2, "climate.theoverclimatemockname2", temps)
    assert entity2

    # fmt: off
    with patch("homeassistant.core.StateMachine.get", side_effect=side_effects.get_side_effects()):
    # fmt: on
        # make the heater heats
        await entity2.async_set_preset_mode(VThermPreset.COMFORT)
        assert entity2.preset_mode == VThermPreset.COMFORT
        assert entity2.power_manager.overpowering_state is STATE_UNKNOWN
        assert entity2.target_temperature == 18

        # set the HVAC mode to heat
        await entity2.async_set_hvac_mode(VThermHvacMode_HEAT)
        await wait_for_local_condition(lambda: entity2.hvac_mode == VThermHvacMode_HEAT)
        assert entity2.hvac_mode == VThermHvacMode_HEAT
        await hass.async_block_till_done()

        # the power of Vtherm should have not been added (cause it has not started) and the entity2 should be shedding
        await wait_for_local_condition(lambda: central_power_manager.started_vtherm_total_power == 1000)

        await wait_for_local_condition(lambda: entity2.power_manager.overpowering_state is STATE_ON)

    # 3. sends a new power sensor event
    await send_max_power_change_event(entity, 2150, now)
    # No change
    await wait_for_local_condition(lambda: central_power_manager.started_vtherm_total_power == 1000)

    await send_power_change_event(entity, 1010, now)
    await wait_for_local_condition(lambda: central_power_manager.started_vtherm_total_power == 0)

    entity.remove_thermostat()
    entity2.remove_thermostat()
