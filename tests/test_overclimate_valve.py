# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long, too-many-lines

""" Test the over_climate with valve regulation """
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch, call, PropertyMock
from datetime import datetime, timedelta, timezone
from typing import Callable

import logging

from homeassistant.core import HomeAssistant, State
from homeassistant.components.climate import SERVICE_SET_TEMPERATURE
from homeassistant.components.number import SERVICE_SET_VALUE
from vtherm_api.command_receipt import AppliedCommandReceipt, CommandAlteration, CommandReceiptKind

from custom_components.versatile_thermostat.thermostat_climate_valve import (
    ThermostatOverClimateValve,
)
from custom_components.versatile_thermostat.opening_degree_algorithm import OpeningClosingDegreeCalculation
from custom_components.versatile_thermostat.underlyings import UnderlyingClimate, UnderlyingValve, UnderlyingValveRegulation
from custom_components.versatile_thermostat.external_manager import ExternalManager
from custom_components.versatile_thermostat.feature_repair_incorrect_state_manager import FeatureRepairIncorrectStateManager
from custom_components.versatile_thermostat.vtherm_hvac_mode import (
    VThermHvacMode,
    VThermHvacMode_UNAVAILABLE,
    VThermHvacMode_UNKNOWN,
)

from .commons import *
from .const import *

logging.getLogger().setLevel(logging.DEBUG)


def _mock_regulated_valve(
    valve_id: str,
    climate_mode: VThermHvacMode | None,
    opening: float | None,
):
    """Create a valve/climate pair for focused direct-valve state tests."""
    threshold = 5
    return SimpleNamespace(
        opening_degree_entity_id=valve_id,
        climate_entity_id=f"climate.{valve_id.rsplit('.', maxsplit=1)[-1]}",
        climate_hvac_mode=climate_mode,
        current_valve_opening=opening,
        is_device_active=opening is not None and opening > threshold,
    )


def _mock_direct_valve_thermostat(
    valves,
    *,
    hvac_mode=VThermHvacMode_HEAT,
    on_percent=0.5,
    sleeping=False,
    recalibrating=False,
    ac_mode=False,
):
    """Create the state required by direct-valve activity calculations."""
    return SimpleNamespace(
        _underlyings_valve_regulation=valves,
        _recalibrate_lock=SimpleNamespace(locked=lambda: recalibrating),
        vtherm_hvac_mode=hvac_mode,
        on_percent=on_percent,
        is_sleeping=sleeping,
        ac_mode=ac_mode,
        _attr_hvac_action=None,
    )


async def test_over_climate_valve_mono(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_climate: MockClimate):
    """Test the normal full start of a thermostat in thermostat_over_climate type"""

    fake_temp_sensor.set_native_value(20)
    fake_ext_temp_sensor.set_native_value(20)
    fake_underlying_climate.set_current_temperature(15)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=2,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_OPENING_DEGREE_LIST: ["number.mock_opening_degree"],
            CONF_CLOSING_DEGREE_LIST: ["number.mock_closing_degree"],
            CONF_SYNC_ENTITY_LIST: ["number.mock_offset_calibration"],
            CONF_SYNC_WITH_CALIBRATION: True,
            CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
        }
        | MOCK_DEFAULT_FEATURE_CONFIG
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG,
    )

    # fake_underlying_climate = MockClimate(hass, "mockUniqueId", "MockClimateName", {})
    fake_opening_degree = await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=10, min=0, max=100)
    fake_closing_degree = await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=90, min=0, max=100)
    fake_offset_calibration = await create_and_register_mock_number(hass, "mock_offset_calibration", "MockOffsetCalibration", value=0, min=-12, max=12, step=0.1)

    # 1. initialize the VTherm
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on

        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert vtherm
        vtherm._set_now(now)
        assert isinstance(vtherm, ThermostatOverClimateValve)

        assert vtherm.name == "TheOverClimateMockName"
        assert vtherm.is_over_climate is True
        assert vtherm.have_valve_regulation is True

        # The experimental history source must resolve on a loaded VTherm,
        # not just on a synthetic namespace, and use the recorded command.
        from custom_components.versatile_thermostat.tpi_history import TPIHistory

        sources = TPIHistory.from_thermostat(hass, vtherm).sources
        assert sources["heating_source"] == vtherm.entity_id
        assert sources["heating_source_kind"] == "valve_open_percent_command_proxy"
        assert sources["safety_source"] is not None
        assert "valve_open_percent" not in vtherm._entity_component_unrecorded_attributes

        assert vtherm.vtherm_hvac_modes == [VThermHvacMode_HEAT, VThermHvacMode_SLEEP, VThermHvacMode_OFF]

        await wait_for_local_condition(lambda: vtherm.hvac_action is HVACAction.OFF)
        assert vtherm.vtherm_hvac_mode is VThermHvacMode_OFF
        assert vtherm.target_temperature == vtherm.min_temp
        assert vtherm.preset_modes == [
            VThermPreset.NONE,
            VThermPreset.FROST,
            VThermPreset.ECO,
            VThermPreset.COMFORT,
            VThermPreset.BOOST,
        ]
        assert vtherm.preset_mode is VThermPreset.NONE
        assert vtherm.safety_manager.is_safety_detected is False
        assert vtherm.window_state is STATE_UNAVAILABLE
        assert vtherm.motion_state is STATE_UNAVAILABLE
        assert vtherm.presence_state is STATE_UNAVAILABLE

        assert vtherm.is_device_active is False
        assert vtherm.valve_open_percent == 0

        # should have been called with EventType.PRESET_EVENT and EventType.HVAC_MODE_EVENT
        assert mock_send_event.call_count == 2
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.NONE}),
                call.send_event(
                    EventType.HVAC_MODE_EVENT,
                    {"hvac_mode": VThermHvacMode_OFF},
                ),
            ]
        )

        # the underlying valve should be closed
        assert fake_opening_degree.native_value == 0
        assert fake_closing_degree.native_value == 100

        # room temperature is set to 20
        assert vtherm.current_temperature == 20

        # the first control cycle synchronizes the device: 20 - 15 + 0
        assert fake_offset_calibration.native_value == 5
        # the mock does not apply the offset to its local temperature: restore the offset the next step starts from
        fake_offset_calibration.set_native_value(0)

        # assert mock_get_state.call_count >= 6  # each temp sensor (2) + each valve (2) + temp synchro (2) + all getState in custom_attributes
        assert vtherm.nb_device_actives == 0

        # initialize the temps with the defaults
        await set_all_climate_preset_temp(hass, vtherm, None, "theoverclimatemockname")

        await send_temperature_change_event(vtherm, 18, now, True)
        await send_ext_temperature_change_event(vtherm, 18, now, True)

        await wait_for_local_condition(lambda: fake_offset_calibration.native_value == 3) # 18 - 15 + 0

    # 2. Starts heating slowly (18 vs 19)
    now = now + timedelta(minutes=1)
    vtherm._set_now(now)

    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        now = now + timedelta(minutes=3) # avoid temporal filter
        vtherm._set_now(now)

        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()

        assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT
        assert vtherm.preset_mode == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19
        assert vtherm.current_temperature == 18
        assert vtherm.valve_open_percent == 40 # 0.3*1 + 0.1*1


        await wait_for_local_condition(lambda: fake_underlying_climate.native_target_temperature == 19)
        assert fake_opening_degree.native_value == 40
        assert fake_closing_degree.native_value == 60

        assert vtherm.hvac_action is HVACAction.HEATING
        assert vtherm.is_device_active is True
        assert vtherm.nb_device_actives == 1

    # 3. Starts heating very slowly (18.9 vs 19)
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)
    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        await send_temperature_change_event(vtherm, 18.9, now, True)
        await hass.async_block_till_done()

        assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT
        assert vtherm.preset_mode == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19
        assert vtherm.current_temperature == 18.9
        assert vtherm.valve_open_percent == 13 # 0.3*0.1 + 0.1*1


        assert fake_opening_degree.native_value == 13
        assert fake_closing_degree.native_value == 87
        assert fake_offset_calibration.native_value == 6.9

        assert vtherm.hvac_action is HVACAction.HEATING
        assert vtherm.is_device_active is True
        assert vtherm.nb_device_actives == 1

    # 4. Stop heating 21 > 19
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)
    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        # set the offset to 3
        fake_offset_calibration.set_native_value(3)
        await hass.async_block_till_done()

        await send_temperature_change_event(vtherm, 21, now, True)
        await hass.async_block_till_done()

        assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT
        assert vtherm.preset_mode == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19
        assert vtherm.current_temperature == 21
        assert vtherm.valve_open_percent == 0 # 0.3* (-2) + 0.1*1

        assert fake_opening_degree.native_value == 0
        assert fake_closing_degree.native_value == 100
        assert fake_offset_calibration.native_value == 9.0 # 6 = 18 (room) - 15 (current of underlying) + 3 (current offset)

        assert vtherm.hvac_action is HVACAction.IDLE
        assert vtherm.is_device_active is False
        assert vtherm.nb_device_actives == 0

    await hass.async_block_till_done()
    vtherm.remove_thermostat()


async def test_over_climate_valve_multi_presence(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_presence_sensor):
    """Test the normal full start of a thermostat in thermostat_over_climate type"""

    fake_temp_sensor.set_native_value(20)
    fake_ext_temp_sensor.set_native_value(20)
    fake_presence_sensor.turn_off()

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=1,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_OPENING_DEGREE_LIST: [
                "number.mock_opening_degree1",
                "number.mock_opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [
                "number.mock_closing_degree1",
                "number.mock_closing_degree2",
            ],
            CONF_OFFSET_CALIBRATION_LIST: [
                "number.mock_offset_calibration1",
                "number.mock_offset_calibration2",
            ],
            CONF_USE_PRESENCE_FEATURE: True,
            CONF_PRESENCE_SENSOR: "binary_sensor.fake_presence_sensor",
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
        }
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG,
    )

    # Create the underlying climate entities
    fake_underlying_climate1: MockClimate = await create_and_register_mock_climate(hass, "mock_climate1", "MockClimateName1")
    fake_underlying_climate2: MockClimate = await create_and_register_mock_climate(hass, "mock_climate2", "MockClimateName2")

    fake_underlying_climate1.set_current_temperature(15)
    fake_underlying_climate2.set_current_temperature(15)

    # Create all the number entities needed for the test
    # Valve 1 is initially open at 11%
    fake_opening_degree1 = await create_and_register_mock_number(hass, "mock_opening_degree1", "MockOpeningDegree1", value=11, min=0, max=100)
    fake_closing_degree1 = await create_and_register_mock_number(hass, "mock_closing_degree1", "MockClosingDegree1", value=89, min=0, max=100)
    fake_offset_calibration1 = await create_and_register_mock_number(hass, "mock_offset_calibration1", "MockOffsetCalibration1", value=0, min=-12, max=12, step=0.1)

    # Valve 2 is initially closed
    fake_opening_degree2 = await create_and_register_mock_number(hass, "mock_opening_degree2", "MockOpeningDegree2", value=0, min=0, max=100)
    fake_closing_degree2 = await create_and_register_mock_number(hass, "mock_closing_degree2", "MockClosingDegree2", value=100, min=0, max=100)
    fake_offset_calibration2 = await create_and_register_mock_number(hass, "mock_offset_calibration2", "MockOffsetCalibration2", value=10, min=-12, max=12, step=0.1)

    # 1. initialize the VTherm
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on

        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
        assert vtherm
        assert isinstance(vtherm, ThermostatOverClimateValve)

        assert vtherm.name == "TheOverClimateMockName"
        assert vtherm.is_over_climate is True
        assert vtherm.have_valve_regulation is True

        vtherm._set_now(now)

        # initialize the temps
        await set_all_climate_preset_temp(hass, vtherm, default_temperatures_away, "theoverclimatemockname")

        await send_temperature_change_event(vtherm, 18, now, True)
        await send_ext_temperature_change_event(vtherm, 18, now, True)
        await send_presence_change_event(vtherm, False, True, now)

        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)

        assert vtherm.target_temperature == 17.2
        assert vtherm.nb_device_actives == 0

    # 2: set presence on -> should activate the valve and change target
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        await send_presence_change_event(vtherm, True, False, now)
        await hass.async_block_till_done()

        assert vtherm.is_device_active is True
        assert vtherm.valve_open_percent == 40

        # Check the underlying entities have been updated
        await wait_for_local_condition(lambda: fake_underlying_climate1.target_temperature == 19.0)
        await wait_for_local_condition(lambda: fake_underlying_climate2.target_temperature == 19.0)
        await wait_for_local_condition(lambda: fake_opening_degree1.native_value == 40)
        await wait_for_local_condition(lambda: fake_closing_degree1.native_value == 60)
        await wait_for_local_condition(lambda: fake_opening_degree2.native_value == 40)
        await wait_for_local_condition(lambda: fake_closing_degree2.native_value == 60)

        assert vtherm.nb_device_actives >= 2 # should be 2 but when run in // with the first test it give 3

    # 3: set presence off -> should deactivate the valve and change target
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        await send_presence_change_event(vtherm, False, True, now)
        await hass.async_block_till_done()

        assert vtherm.is_device_active is False
        assert vtherm.valve_open_percent == 0

        # Check the underlying entities have been updated
        await wait_for_local_condition(lambda: fake_underlying_climate1.target_temperature == 17.2)
        await wait_for_local_condition(lambda: fake_underlying_climate2.target_temperature == 17.2)
        await wait_for_local_condition(lambda: fake_opening_degree1.native_value == 0)
        await wait_for_local_condition(lambda: fake_closing_degree1.native_value == 100)
        await wait_for_local_condition(lambda: fake_opening_degree2.native_value == 0)
        await wait_for_local_condition(lambda: fake_closing_degree2.native_value == 100)

        assert vtherm.nb_device_actives == 0

    await hass.async_block_till_done()
    vtherm.remove_thermostat()


async def test_over_climate_valve_multi_min_opening_degrees(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Test the normal full start of a thermostat in thermostat_over_climate type
    with valve_regulation and min_opening_degreess set"""

    fake_temp_sensor.set_native_value(20)
    fake_ext_temp_sensor.set_native_value(20)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=2,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_OPENING_DEGREE_LIST: [
                "number.mock_opening_degree1",
                "number.mock_opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [
                "number.mock_closing_degree1",
                "number.mock_closing_degree2",
            ],
            CONF_SYNC_ENTITY_LIST: [
                "number.mock_offset_calibration1",
                "number.mock_offset_calibration2",
            ],
            CONF_SYNC_WITH_CALIBRATION: True,
            CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_MIN_OPENING_DEGREES: "60,70",
            CONF_MAX_CLOSING_DEGREE: 90,
        }
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG,
    )

    # Create the underlying climate entities
    fake_underlying_climate1: MockClimate = await create_and_register_mock_climate(hass, "mock_climate1", "MockClimateName1")
    fake_underlying_climate2: MockClimate = await create_and_register_mock_climate(hass, "mock_climate2", "MockClimateName2")

    # Create all the number entities needed for the test
    # Valve 1 is initially open at 20%
    fake_opening_degree1 = await create_and_register_mock_number(hass, "mock_opening_degree1", "MockOpeningDegree1", value=20, min=0, max=100)
    fake_closing_degree1 = await create_and_register_mock_number(hass, "mock_closing_degree1", "MockClosingDegree1", value=80, min=0, max=100)
    fake_offset_calibration1 = await create_and_register_mock_number(hass, "mock_offset_calibration1", "MockOffsetCalibration1", value=0, min=-12, max=12, step=0.1)

    # Valve 2 is initially open at 20%
    fake_opening_degree2 = await create_and_register_mock_number(hass, "mock_opening_degree2", "MockOpeningDegree2", value=20, min=0, max=100)
    fake_closing_degree2 = await create_and_register_mock_number(hass, "mock_closing_degree2", "MockClosingDegree2", value=80, min=0, max=100)
    fake_offset_calibration2 = await create_and_register_mock_number(hass, "mock_offset_calibration2", "MockOffsetCalibration2", value=10, min=-12, max=12, step=0.1)

    # 1. initialize the VTherm
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on

        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
        assert vtherm
        assert isinstance(vtherm, ThermostatOverClimateValve)

        assert vtherm.name == "TheOverClimateMockName"
        assert vtherm.is_over_climate is True
        assert vtherm.have_valve_regulation is True

        vtherm._set_now(now)

        # initialize the temps
        await set_all_climate_preset_temp(hass, vtherm, default_temperatures, "theoverclimatemockname")

        # the room temperature of the uderlying climates
        fake_underlying_climate1.set_current_temperature(20)
        fake_underlying_climate2.set_current_temperature(20)

        # check initial state of the valve
        await wait_for_local_condition(lambda: fake_opening_degree1.native_value == 10) # 100 (max) - 90 (max closing)
        await wait_for_local_condition(lambda: fake_opening_degree2.native_value == 10)  # 100 - 90

        # Starts the VTherm in comfort mode
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)

        await hass.async_block_till_done()

        # the valve are considered as closed because the max_closing_degree is reached but the climate is Idle (room temp=20 and target=19)
        await wait_for_local_condition(lambda: vtherm.is_device_active is False)

        assert vtherm.target_temperature == 19
        assert vtherm.nb_device_actives == 0
        assert vtherm.hvac_action == HVACAction.IDLE # 10 > threshold of 5

    # 2: set temperature -> should activate the valve and change target
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)

    # The first control cycle has already synchronized the offsets, and the mocks do not apply them to their
    # local temperature: restore the offsets this step starts from
    fake_offset_calibration1.set_native_value(0)
    fake_offset_calibration2.set_native_value(10)

    # await send_temperature_change_event(vtherm, 18, now, True)
    fake_underlying_climate1.set_current_temperature(17)
    fake_underlying_climate2.set_current_temperature(15)
    fake_temp_sensor.set_native_value(18)
    await wait_for_local_condition(lambda: fake_offset_calibration1.native_value == 18 - 17 + 0)
    await wait_for_local_condition(lambda: fake_offset_calibration2.native_value == min(12, 18 - 15 + 10))

    assert fake_offset_calibration1.native_value == 18 - 17 + 0 # 18 (room) - 17 (current of underlying) + 0 (current offset)
    assert fake_offset_calibration2.native_value == min(12, 18 - 15 + 10)

    await wait_for_local_condition(lambda: vtherm.is_device_active is True)
    assert vtherm.valve_open_percent == 20

    # Check the valve values - min opening is 60 for valve1, 70 for valve2
    # With 20% opening: valve1 = 60 + 20*0.4 = 68, valve2 = 70 + 20*0.3 = 76
    await wait_for_local_condition(lambda: fake_opening_degree1.native_value == 68)
    assert fake_closing_degree1.native_value == 32
    assert fake_opening_degree2.native_value == 76
    assert fake_closing_degree2.native_value == 24

    assert vtherm.nb_device_actives >= 2 # should be 2 but when run in // with the first test it give 3

    # 3: set high temperature -> should deactivate the valve and change target
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)

    # await send_temperature_change_event(vtherm, 22, now, True)
    fake_temp_sensor.set_native_value(22)
    await wait_for_local_condition(lambda: fake_offset_calibration1.native_value == 22 - 17 + 1)
    await wait_for_local_condition(lambda: fake_offset_calibration2.native_value == min(12, 22 - 15 + 12))

    await wait_for_local_condition(lambda: fake_opening_degree1.native_value == 10) # 100 (max) - 90 (max closing)
    await wait_for_local_condition(lambda: fake_opening_degree2.native_value == 10)  # 100 - 90
    assert vtherm.is_device_active is False # 10 is considered as active
    assert vtherm.valve_open_percent == 0

    # The valves should be closed to max_closing_degree=90
    assert fake_opening_degree1.native_value == 10  # 100 - 90
    assert fake_closing_degree1.native_value == 90
    assert fake_offset_calibration1.native_value == 6.0 #
    assert fake_opening_degree2.native_value == 10  # 100 - 90
    assert fake_closing_degree2.native_value == 90
    assert fake_offset_calibration2.native_value == 12

    assert vtherm.nb_device_actives == 0 # both valve are closed

    # 4. restart the VTherm
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)

    fake_temp_sensor.set_native_value(18)
    # fake_ext_temp_sensor.set_native_value(0)
    await wait_for_local_condition(lambda: fake_offset_calibration1.native_value == 18 - 17 + 6)
    await wait_for_local_condition(lambda: fake_offset_calibration2.native_value == min(12, 18 - 12 + 12))

    assert vtherm.is_device_active is True
    await wait_for_local_condition(lambda: vtherm.valve_open_percent == 20)

    # Check the valve values again
    assert fake_opening_degree1.native_value == 68
    assert fake_closing_degree1.native_value == 32
    assert fake_offset_calibration1.native_value == 7
    assert fake_opening_degree2.native_value == 76
    assert fake_closing_degree2.native_value == 24
    assert fake_offset_calibration2.native_value == 12

    assert vtherm.nb_device_actives >= 2

    # 5. Stop the Vtherm -> should set the opening degree to the min value
    now = now + timedelta(minutes=1)
    vtherm._set_now(now)

    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    await hass.async_block_till_done()

    assert vtherm.is_device_active is False
    assert vtherm.valve_open_percent == 0

    # The valves should be closed to max_closing_degree=90
    assert fake_opening_degree1.native_value == 10  # 100 - 90
    assert fake_closing_degree1.native_value == 90
    assert fake_opening_degree2.native_value == 10  # 100 - 90
    assert fake_closing_degree2.native_value == 90

    assert vtherm.nb_device_actives == 0

    await hass.async_block_till_done()
    vtherm.remove_thermostat()


async def test_over_climate_valve_vtherm_hvac_mode_sleep(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Test the HVAMODE_SLEEP of a thermostat_over_climate type"""

    fake_temp_sensor.set_native_value(18)
    fake_ext_temp_sensor.set_native_value(18)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=2,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 5,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_TPI_THRESHOLD_LOW: 0.0,
            CONF_TPI_THRESHOLD_HIGH: 0.0,
            CONF_OPENING_DEGREE_LIST: ["number.mock_opening_degree"],
            CONF_CLOSING_DEGREE_LIST: ["number.mock_closing_degree"],
            CONF_SYNC_ENTITY_LIST: ["number.mock_offset_calibration"],
            CONF_SYNC_WITH_CALIBRATION: True,
            CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
        }
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG,
    )

    # Create the underlying climate entity
    fake_underlying_climate: MockClimate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName")

    # Create all the number entities needed for the test
    # Valve is initially open at 11%
    fake_opening_degree = await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=11, min=0, max=100)
    fake_closing_degree = await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=89, min=0, max=100)
    fake_offset_calibration = await create_and_register_mock_number(hass, "mock_offset_calibration", "MockOffsetCalibration", value=0, min=-12, max=12, step=0.1)

    # 1. initialize the VTherm
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on

        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert vtherm
        assert isinstance(vtherm, ThermostatOverClimateValve)

        assert vtherm.name == "TheOverClimateMockName"
        assert vtherm.is_over_climate is True
        assert vtherm.have_valve_regulation is True
        assert vtherm.vtherm_hvac_modes == [VThermHvacMode_HEAT, VThermHvacMode_SLEEP, VThermHvacMode_OFF]
        await wait_for_local_condition(
            lambda: vtherm.hvac_action is HVACAction.OFF, hass=hass
        )
        assert vtherm.hvac_action is HVACAction.OFF
        assert vtherm.vtherm_hvac_mode is VThermHvacMode_OFF
        assert vtherm.valve_open_percent == 0
        assert vtherm.is_sleeping is False

        vtherm._set_now(now)

        # initialize the temps
        await set_all_climate_preset_temp(hass, vtherm, None, "theoverclimatemockname")

        fake_underlying_climate.set_current_temperature(18)

        # 2. Starts heating slowly (18 vs 19)
        now = now + timedelta(minutes=5)  # satisfy the normal regulation period
        vtherm._set_now(now)

        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        now = now + timedelta(minutes=5)  # satisfy the normal regulation period
        vtherm._set_now(now)

        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_HEAT)

        assert vtherm.preset_mode == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19
        assert vtherm.current_temperature == 18
        assert vtherm.valve_open_percent == 40 # 0.3*1 + 0.1*1
        assert vtherm.is_sleeping is False

        # Check the valve values
        await wait_for_local_condition(lambda: fake_opening_degree.native_value == 37)
        await wait_for_local_condition(lambda: fake_closing_degree.native_value == 63)

    # 3. set hvac_mode to SLEEP -> should turn off the VTherm and set the valve opening to 100%
    now = now + timedelta(minutes=2)
    vtherm._set_now(now)
    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        await vtherm.async_set_hvac_mode(VThermHvacMode_SLEEP)
        await hass.async_block_till_done()
        await wait_for_local_condition(lambda: vtherm._underlyings[0].state_manager.get_state('climate.mock_climate').state == HVACMode.HEAT)
        assert vtherm.hvac_mode == VThermHvacMode_OFF

        assert vtherm.vtherm_hvac_mode is VThermHvacMode_SLEEP
        assert vtherm.preset_mode == VThermPreset.COMFORT # no change
        assert vtherm.target_temperature == 19 # no change
        assert vtherm.current_temperature == 18
        assert vtherm.valve_open_percent == 100 # should be 100%
        assert vtherm.is_sleeping is True
        assert vtherm.hvac_off_reason == HVAC_OFF_REASON_SLEEP_MODE

        # Check the valve values
        assert fake_opening_degree.native_value == 100
        assert fake_closing_degree.native_value == 0

        assert vtherm.hvac_action is HVACAction.OFF
        assert vtherm.is_device_active is True
        assert vtherm.nb_device_actives == 1
        assert vtherm.device_actives == ["number.mock_opening_degree"]
        assert vtherm.devices_calling_for_boiler == []

    # 4. set hvac_mode to HEAT -> should turn on the VTherm and set the valve opening to something < 100%
    now = now + timedelta(minutes=2)
    vtherm._set_now(now)
    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        # underlying and vtherm should ne in HEAT mode
        await wait_for_local_condition(lambda: vtherm._underlyings[0].state_manager.get_state('climate.mock_climate').state == HVACMode.HEAT)
        assert vtherm.hvac_mode == VThermHvacMode_HEAT

        assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT
        assert vtherm.preset_mode == VThermPreset.COMFORT # no change
        assert vtherm.target_temperature == 19 # no change
        assert vtherm.current_temperature == 18
        assert vtherm.valve_open_percent == 40 # should be 40% (as before)
        assert vtherm.is_sleeping is False
        assert vtherm.hvac_off_reason is None

        # Check the valve values
        await wait_for_local_condition(lambda: fake_opening_degree.native_value == 37)
        await wait_for_local_condition(lambda: fake_closing_degree.native_value == 63)

        assert vtherm.hvac_action is HVACAction.HEATING
        assert vtherm.is_device_active is True
        assert vtherm.nb_device_actives == 1

    # 5. The forced transition must still retain a value filtered by dpercent.
    # on_percent is patched (safe_on_percent is an alias of it) because the cycle scheduler
    # reads it to apply the valve command, not only recalculate().
    now = now + timedelta(minutes=1)
    vtherm._set_now(now)
    await vtherm.async_set_hvac_mode(VThermHvacMode_SLEEP)
    await hass.async_block_till_done()
    assert vtherm.valve_open_percent == 100
    assert fake_opening_degree.native_value == 100

    now = now + timedelta(minutes=1)
    vtherm._set_now(now)
    with patch(
        "custom_components.versatile_thermostat.thermostat_climate_valve.ThermostatOverClimateValve.on_percent",
        new_callable=PropertyMock,
        return_value=0.98,
    ):
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()

    assert vtherm.valve_open_percent == 100
    assert fake_opening_degree.native_value == 100
    assert fake_closing_degree.native_value == 0

    # Preserve the asymmetric dpercent bounds even when recalculation is forced.
    vtherm._valve_open_percent = 50
    vtherm._last_calculation_timestamp = now
    with patch(
        "custom_components.versatile_thermostat.thermostat_climate_valve.ThermostatOverClimateValve.on_percent",
        new_callable=PropertyMock,
        return_value=0.45,
    ):
        vtherm.recalculate(force=True)
    assert vtherm.valve_open_percent == 50

    with patch(
        "custom_components.versatile_thermostat.thermostat_climate_valve.ThermostatOverClimateValve.on_percent",
        new_callable=PropertyMock,
        return_value=0.55,
    ):
        vtherm.recalculate(force=True)
    assert vtherm.valve_open_percent == 55

    await hass.async_block_till_done()
    vtherm.remove_thermostat()


def test_over_climate_valve_sleep_uses_cool_in_ac_mode(hass: HomeAssistant):
    """Sleep keeps an AC-mode TRV physically active in COOL mode."""
    thermostat = MagicMock(spec=ThermostatOverClimateValve)
    thermostat.ac_mode = True

    assert ThermostatOverClimateValve.get_underlying_hvac_mode(thermostat, VThermHvacMode_SLEEP) is VThermHvacMode_COOL
    assert ThermostatOverClimateValve.get_underlying_hvac_mode(thermostat, VThermHvacMode_OFF) is VThermHvacMode_OFF


async def test_over_climate_valve_period_min(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Test the regulation min parameter for an over climate with direct valve regulation"""

    fake_temp_sensor.set_native_value(18)
    fake_ext_temp_sensor.set_native_value(18)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=2,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,  # The important parameter
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_OPENING_DEGREE_LIST: ["number.mock_opening_degree"],
            CONF_CLOSING_DEGREE_LIST: ["number.mock_closing_degree"],
            CONF_SYNC_ENTITY_LIST: ["number.mock_offset_calibration"],
            CONF_SYNC_WITH_CALIBRATION: True,
            CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
        }
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG
        | {CONF_SAFETY_DELAY_MIN: 60},
    )

    # Create the underlying climate entity
    fake_underlying_climate: MockClimate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName")

    # Create all the number entities needed for the test
    # Valve is initially open at 40%
    fake_opening_degree = await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=40, min=0, max=100, step=1)
    fake_closing_degree = await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=60, min=0, max=100, step=1)
    fake_offset_calibration = await create_and_register_mock_number(hass, "mock_offset_calibration", "MockOffsetCalibration", value=0, min=-12, max=12, step=0.1)

    # 1. initialize the VTherm
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on

        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
        assert vtherm
        assert isinstance(vtherm, ThermostatOverClimateValve)

        assert vtherm.name == "TheOverClimateMockName"
        assert vtherm.is_over_climate is True
        assert vtherm.have_valve_regulation is True

        vtherm._set_now(now)

        # initialize the temps
        await set_all_climate_preset_temp(hass, vtherm, default_temperatures, "theoverclimatemockname")

        fake_underlying_climate.set_current_temperature(18)

        # 2. Starts heating slowly (18 vs 19)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()

    now = now + timedelta(minutes=3) # > period min -> regulation will be done
    vtherm._set_now(now)

    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()

    assert vtherm.target_temperature == 19
    assert vtherm.valve_open_percent == 40 # 0.3*1 + 0.1*1

    # Check the valve values
    assert fake_opening_degree.native_value == 40
    assert fake_closing_degree.native_value == 60

    # 3. Change current temp under one minute -> nothing happens
    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        now = now + timedelta(minutes=1) # < period min -> regulation will not be done
        vtherm._set_now(now)

        await send_temperature_change_event(vtherm, 17, now, True)
        await hass.async_block_till_done()

        assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT
        assert vtherm.preset_mode == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19
        assert vtherm.current_temperature == 17
        assert vtherm.valve_open_percent == 40 # no changes

        # Check the valve values - should not have changed
        assert fake_opening_degree.native_value == 40
        assert fake_closing_degree.native_value == 60

        assert vtherm.hvac_action is HVACAction.HEATING
        assert vtherm.is_device_active is True
        assert vtherm.nb_device_actives == 1

    # 4. Change current temp above 2 minutes -> changes will happens
    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on
        now = now + timedelta(minutes=3) # > period min -> regulation will be done
        vtherm._set_now(now)

        await send_temperature_change_event(vtherm, 16, now, True)
        await hass.async_block_till_done()

        assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT
        assert vtherm.preset_mode == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19
        assert vtherm.current_temperature == 16
        assert vtherm.valve_open_percent == 100 # changes !

        # Check the valve values - should have changed
        assert fake_opening_degree.native_value == 100
        assert fake_closing_degree.native_value == 0

        assert vtherm.hvac_action is HVACAction.HEATING
        assert vtherm.is_device_active is True
        assert vtherm.nb_device_actives == 1

    await hass.async_block_till_done()
    vtherm.remove_thermostat()


@pytest.mark.parametrize(
    "brut_valve_open_percent,min_opening_degree,max_closing_degree,max_opening_degree,opening_threshold,expected_opening",
    # fmt: off
    #    brut_valve_open_percent   min_opening_degree    max_closing_degree    max_opening_degree    opening_threshold    expected_opening
    [
        (0,                        0,                    100,                  100,                  0,                   0),  # full range and 0 -> 0% (no changes)
        (10,                       0,                    100,                  100,                  0,                   10),  # full range and 10 -> 10% (no changes)
        (0,                        10,                   100,                  100,                  10,                  0),  # 10-100 range and 0 -> fully close cause max_close = 100%
        (0,                        10,                   80,                   100,                  10,                  20),   # 10-80 range and 0 -> close -> open to the 1-max_closing
        (5,                        10,                   80,                   100,                  10,                  20),   # 10-80 range and 5 -> close -> open to the 1-max_closing
        (10,                       10,                   80,                   100,                  10,                  20),   # 10-80 range and 10 -> effective floor
        (20,                       10,                   80,                   100,                  10,                  20),   # 10-80 range and 20 -> open -> 20% opening
        (30,                       10,                   80,                   100,                  10,                  30),   # 10-80 range and 30 -> open -> 30% opening
        (50,                       10,                   80,                   100,                  10,                  50),   # 10-80 range and 50 -> open -> 50% opening
        (80,                       10,                   80,                   100,                  10,                  80),   # 10-80 range and 80 -> open -> 80% opening
        (90,                       10,                   80,                   100,                  10,                  90),   # 10-80 range and 90 -> open -> 90% opening
        (100,                      10,                   80,                   100,                  10,                  100),  # 10-80 range and 100 -> open -> 100% opening
        # With max_opening_degree
        (50,                       10,                   80,                   200,                  10,                  94),   # 10-200 range and 50 -> open -> 94% opening
        (100,                      10,                   80,                   150,                  10,                  150),  # 10-150 range and 100 -> open -> 150% opening
        # With different opening_threshold
        (10,                       15,                   80,                   100,                  20,                  20),   # 10-100 range open at min 15 and brut =10 < threashold (20) -> 20 (100-80)
        (20,                       15,                   80,                   100,                  20,                  20),   # 10-100 range open at min 15 and brut =20 = threashold (20) -> 20 (floor)
        (40,                       15,                   80,                   100,                  20,                  36),   # 10-100 range open at min 15 and brut =40 = threashold (20) -> 15 (min_opening + interpolation)
        (80,                       15,                   80,                   100,                  20,                  79),   # 10-100 range open at min 15 and brut =80 = threashold (20) -> 83 (min_opening + interpolation)
        (100,                      15,                   80,                   100,                  20,                  100),  # 10-100 range open at min 15 and brut =100 = threashold (20) -> 100 (min_opening + interpolation = max_opening_degree)
        (100,                      15,                   80,                   150,                  20,                  150),  # 10-100 range open at min 15 and brut =100 = threashold (20) -> 150 (min_opening + interpolation = max_opening_degree)
        # The opening command remains at the floor when interpolation starts below it.
        (29,                       10,                   60,                   100,                  30,                  40),
        (30,                       10,                   60,                   100,                  30,                  40),
        (35,                       10,                   60,                   100,                  30,                  40),
        # A physical maximum below the raw threshold remains valid at full demand.
        (100,                      10,                   100,                   50,                   60,                  50),
        # Test of @Tomtom13
        (1,                        10,                   100,                  100,                  0,                   11),   # 10-100 range and 0 -> fully close cause max_close = 100%
        # Error test when min_opening_degree >= max_opening_degree (then threshold is used)
        (40,                       50,                   80,                    40,                  15,                  22),  # use threshold instead of min_opening_degree
        # A threshold at 100 must not divide by zero and reaches max opening at full need
        (100,                      10,                   100,                  100,                 100,                 100),
    ],
    # fmt: on
)
async def test_min_max_closing_degrees_algo(
    hass: HomeAssistant, skip_hass_states_get, brut_valve_open_percent, min_opening_degree, max_closing_degree, max_opening_degree, opening_threshold, expected_opening
):
    """Test the min and max opening degrees as described here: https://github.com/jmcollin78/versatile_thermostat/issues/1220"""

    # Calculate opening/closing degrees
    opening, closing = OpeningClosingDegreeCalculation.calculate_opening_closing_degree(
        brut_valve_open_percent=brut_valve_open_percent,
        min_opening_degree=min_opening_degree,
        max_closing_degree=max_closing_degree,
        max_opening_degree=max_opening_degree,
        opening_threshold=opening_threshold,
    )

    # Assert expected values
    assert opening == expected_opening, f"Expected opening {expected_opening}%, got {opening}%"
    assert closing == 100 - expected_opening, f"Expected closing {100 - expected_opening}%, got {closing}%"
    assert opening + closing == 100, "Opening + Closing should equal 100%"


async def test_valve_regulation_never_sends_below_effective_floor(hass: HomeAssistant):
    """Keep opening and closing commands coherent around the control threshold."""
    thermostat = MagicMock()
    thermostat.external_manager = ExternalManager(thermostat)
    valve = UnderlyingValveRegulation(
        hass=hass,
        thermostat=thermostat,
        climate_underlying=MagicMock(),
        opening_degree_entity_id="number.opening",
        closing_degree_entity_id="number.closing",
        min_opening_degree=10,
        max_opening_degree=100,
        max_closing_degree=60,
        opening_threshold=30,
    )
    valve.send_value_to_number = AsyncMock()

    for demand in (29, 31, 0):
        valve._percent_open = demand
        await valve.send_percent_open()

    valve.send_value_to_number.assert_has_awaits(
        [
            call("number.opening", 40),
            call("number.closing", 60),
            call("number.opening", 40),
            call("number.closing", 60),
            call("number.opening", 40),
            call("number.closing", 60),
        ]
    )


# @pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_over_climate_valve_max_opening_degree(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Test the normal full start of a thermostat in thermostat_over_climate type
    with valve_regulation and max_opening_degree set"""

    fake_temp_sensor.set_native_value(20)
    fake_ext_temp_sensor.set_native_value(20)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=2,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_OPENING_DEGREE_LIST: [
                "number.mock_opening_degree1",
                "number.mock_opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [
                "number.mock_closing_degree1",
                "number.mock_closing_degree2",
            ],
            CONF_SYNC_DEVICE_INTERNAL_TEMP: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_MAX_OPENING_DEGREES: "80,85",
        }
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG,
    )

    # Create the underlying climate entities
    fake_underlying_climate1: MockClimate = await create_and_register_mock_climate(hass, "mock_climate1", "MockClimateName1")
    fake_underlying_climate2: MockClimate = await create_and_register_mock_climate(hass, "mock_climate2", "MockClimateName2")

    fake_underlying_climate1.set_current_temperature(15)
    fake_underlying_climate2.set_current_temperature(15)

    # Create all the number entities needed for the test
    # Valve 1 is initially open at 10%
    fake_opening_degree1 = await create_and_register_mock_number(hass, "mock_opening_degree1", "MockOpeningDegree1", value=10, min=0, max=100)
    fake_closing_degree1 = await create_and_register_mock_number(hass, "mock_closing_degree1", "MockClosingDegree1", value=90, min=0, max=100)

    # Valve 2 is initially closed
    fake_opening_degree2 = await create_and_register_mock_number(hass, "mock_opening_degree2", "MockOpeningDegree2", value=0, min=0, max=100)
    fake_closing_degree2 = await create_and_register_mock_number(hass, "mock_closing_degree2", "MockClosingDegree2", value=100, min=0, max=100)

    # 1. initialize the VTherm
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # fmt: off
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
    # fmt: on

        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
        assert vtherm
        assert isinstance(vtherm, ThermostatOverClimateValve)

        assert vtherm.name == "TheOverClimateMockName"
        assert vtherm.is_over_climate is True
        assert vtherm.have_valve_regulation is True

        vtherm._set_now(now)

        # initialize the temps
        await set_all_climate_preset_temp(hass, vtherm, default_temperatures, "theoverclimatemockname")

        await send_temperature_change_event(vtherm, 20, now, True)
        await send_ext_temperature_change_event(vtherm, 20, now, True)

        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)

        await wait_for_local_condition(lambda: fake_underlying_climate1.state == HVACMode.HEAT)
        await wait_for_local_condition(lambda: fake_underlying_climate2.state == HVACMode.HEAT)

        assert vtherm.target_temperature == 19
        assert vtherm.nb_device_actives == 0

    # 2: set temperature to 15°C (far from target 19°C) -> should activate the valve but limit to max_opening_degree (80%)
    # Without max_opening_degree, the valve would open to 100% (0.3 * 4 + 0.1 * 4 = 1.6 -> 100%)
    # With max_opening_degree=80, it should cap at 80%
    now = now + timedelta(minutes=3)
    vtherm._set_now(now)

    await send_temperature_change_event(vtherm, 15, now, True)
    await hass.async_block_till_done()

    await wait_for_local_condition(lambda: fake_underlying_climate1.state == HVACMode.HEAT)
    await wait_for_local_condition(lambda: fake_underlying_climate2.state == HVACMode.HEAT)

    # With dT=4 and coefficients: 0.3*4 + 0.1*4 = 1.6 -> normally 100%, but capped at max_opening_degrees
    assert vtherm.valve_open_percent == 100

    # Check the valve values
    assert fake_opening_degree1.native_value == 80  # max is 80 for valve1
    assert fake_closing_degree1.native_value == 20
    assert fake_opening_degree2.native_value == 85  # max is 85 for valve2
    assert fake_closing_degree2.native_value == 15

    assert vtherm.is_device_active is True
    assert vtherm.nb_device_actives >= 2

    vtherm.remove_thermostat()
    await hass.async_block_till_done()


async def test_over_climate_valve_bug_1798(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Test the bug described in issue 1798: if opening_degree is < opening_threshold, then the VTherm heating state is not compliant with the valve state"""

    fake_temp_sensor.set_native_value(20)
    fake_ext_temp_sensor.set_native_value(20)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=2,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_OPENING_DEGREE_LIST: [
                "number.mock_opening_degree1",
                "number.mock_opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [
                "number.mock_closing_degree1",
                "number.mock_closing_degree2",
            ],
            CONF_SYNC_DEVICE_INTERNAL_TEMP: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            # CONF_OPENING_THRESHOLD_DEGREE: 5,  # important parameter for this test
            CONF_MAX_CLOSING_DEGREE: 95,  # important parameter for this test
        }
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG,
    )

    # Create the underlying climate entities
    fake_underlying_climate1: MockClimate = await create_and_register_mock_climate(hass, "mock_climate1", "MockClimateName1")
    fake_underlying_climate2: MockClimate = await create_and_register_mock_climate(hass, "mock_climate2", "MockClimateName2")

    # Create all the number entities needed for the test
    # Valve 1 is initially open at 10%
    fake_opening_degree1 = await create_and_register_mock_number(hass, "mock_opening_degree1", "MockOpeningDegree1", value=10, min=0, max=100)
    fake_closing_degree1 = await create_and_register_mock_number(hass, "mock_closing_degree1", "MockClosingDegree1", value=90, min=0, max=100)

    # Valve 2 is initially closed
    fake_opening_degree2 = await create_and_register_mock_number(hass, "mock_opening_degree2", "MockOpeningDegree2", value=0, min=0, max=100)
    fake_closing_degree2 = await create_and_register_mock_number(hass, "mock_closing_degree2", "MockClosingDegree2", value=100, min=0, max=100)

    # 1. initialize the VTherm
    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    vtherm: ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert vtherm
    assert isinstance(vtherm, ThermostatOverClimateValve)

    assert vtherm.name == "TheOverClimateMockName"
    assert vtherm.is_over_climate is True
    assert vtherm.have_valve_regulation is True

    vtherm._set_now(now)

    # initialize the temps
    await set_all_climate_preset_temp(hass, vtherm, default_temperatures, "theoverclimatemockname")

    # TPI algo should returns 2%, valve are open at 10%
    # fmt: off
    with patch("custom_components.versatile_thermostat.thermostat_climate_valve.ThermostatOverClimateValve.valve_open_percent", new_callable=PropertyMock,return_value=2), \
         patch("custom_components.versatile_thermostat.underlyings.UnderlyingValveRegulation.last_sent_opening_value", new_callable=PropertyMock,return_value=10), \
         patch("custom_components.versatile_thermostat.underlyings.UnderlyingValveRegulation.current_valve_opening", new_callable=PropertyMock,return_value=10), \
         patch("custom_components.versatile_thermostat.underlyings.UnderlyingValveRegulation.percent_open", new_callable=PropertyMock,return_value=0), \
         patch("custom_components.versatile_thermostat.underlying_state_manager.UnderlyingStateManager.get_state", return_value=State("climate.mock_climate1", state=HVACMode.HEAT,attributes={"current_temperature": 18, "hvac_action": HVACAction.HEATING})):
    # fmt: on
        assert vtherm.valve_open_percent == 2

        vtherm.calculate_hvac_action()
        assert vtherm.hvac_action == HVACAction.HEATING

        assert vtherm.is_device_active is True
        assert vtherm.nb_device_actives == 2
        assert vtherm.device_actives == ["number.mock_opening_degree1", "number.mock_opening_degree2"]  # Valve are active becaue 10 > threshold (5)

    # TPI algo should returns 15%, valve are open at 10%
    # fmt: off
    with patch("custom_components.versatile_thermostat.thermostat_climate_valve.ThermostatOverClimateValve.valve_open_percent", new_callable=PropertyMock,return_value=15), \
         patch("custom_components.versatile_thermostat.underlyings.UnderlyingValveRegulation.last_sent_opening_value", new_callable=PropertyMock,return_value=4), \
         patch("custom_components.versatile_thermostat.underlyings.UnderlyingValveRegulation.current_valve_opening", new_callable=PropertyMock,return_value=4), \
         patch("custom_components.versatile_thermostat.underlyings.UnderlyingValveRegulation.percent_open", new_callable=PropertyMock,return_value=15), \
         patch("custom_components.versatile_thermostat.underlying_state_manager.UnderlyingStateManager.get_state", return_value=State("climate.mock_climate1", state=HVACMode.HEAT,attributes={"current_temperature": 18, "hvac_action": HVACAction.IDLE})):
    # fmt: on
        assert vtherm.valve_open_percent == 15

        vtherm.calculate_hvac_action()
        assert vtherm.hvac_action == HVACAction.IDLE

        assert vtherm.is_device_active is False
        assert vtherm.nb_device_actives == 0
        assert vtherm.device_actives == []

    vtherm.remove_thermostat()


@pytest.mark.parametrize(
    "opening, expected_active",
    [(20, False), (21, True), (None, False)],
)
def test_direct_valve_observed_activity_threshold(opening, expected_active):
    """Observed valve activity uses a strict threshold and ignores unknown openings."""
    underlying = SimpleNamespace(
        current_valve_opening=opening,
        _max_closing_degree=80,
    )

    assert (
        UnderlyingValveRegulation.is_device_active.fget(underlying)
        is expected_active
    )


@pytest.mark.parametrize("sleeping, recalibrating", [(True, False), (False, True)])
def test_open_valve_remains_observed_during_sleep_and_recalibration(
    sleeping, recalibrating
):
    """Sleep and recalibration suppress action and demand, not valve observation."""
    valve = _mock_regulated_valve(
        "number.opening", VThermHvacMode_HEAT, 40
    )
    thermostat = _mock_direct_valve_thermostat(
        [valve], sleeping=sleeping, recalibrating=recalibrating
    )

    observed = ThermostatOverClimateValve.device_actives.fget(thermostat)
    thermostat.device_actives = observed
    assert observed == ["number.opening"]
    assert ThermostatOverClimateValve.is_device_active.fget(thermostat) is True
    assert (
        ThermostatOverClimateValve.devices_calling_for_boiler.fget(thermostat)
        == []
    )
    assert (
        ThermostatOverClimateValve.calculate_hvac_action(thermostat)
        is HVACAction.OFF
    )


@pytest.mark.parametrize(
    "hvac_mode, on_percent, pairs, expected",
    [
        (
            VThermHvacMode_HEAT,
            0.5,
            [
                _mock_regulated_valve("number.open_off", VThermHvacMode_OFF, 40),
                _mock_regulated_valve("number.closed_heat", VThermHvacMode_HEAT, 0),
            ],
            [],
        ),
        (
            VThermHvacMode_HEAT,
            0.5,
            [_mock_regulated_valve("number.open_unknown", VThermHvacMode_UNKNOWN, 40)],
            ["number.open_unknown"],
        ),
        (
            VThermHvacMode_HEAT,
            0.5,
            [
                _mock_regulated_valve(
                    "number.open_unavailable", VThermHvacMode_UNAVAILABLE, 40
                )
            ],
            ["number.open_unavailable"],
        ),
        (
            VThermHvacMode_HEAT,
            0,
            [_mock_regulated_valve("number.open_heat", VThermHvacMode_HEAT, 40)],
            [],
        ),
        (
            VThermHvacMode_HEAT,
            0.5,
            [_mock_regulated_valve("number.open_heat", VThermHvacMode_HEAT, 40)],
            ["number.open_heat"],
        ),
    ],
)
def test_direct_valve_boiler_eligibility_uses_each_pair_and_demand(
    hvac_mode, on_percent, pairs, expected
):
    """Boiler eligibility uses the paired climate mode and positive demand."""
    thermostat = _mock_direct_valve_thermostat(
        pairs, hvac_mode=hvac_mode, on_percent=on_percent
    )

    assert (
        ThermostatOverClimateValve.devices_calling_for_boiler.fget(thermostat)
        == expected
    )


@pytest.mark.parametrize(
    "climate_mode, opening, ac_mode, expected_action",
    [
        (VThermHvacMode_HEAT, 40, False, HVACAction.HEATING),
        (VThermHvacMode_COOL, 40, False, HVACAction.COOLING),
        (VThermHvacMode_HEAT, 0, False, HVACAction.IDLE),
        (VThermHvacMode_OFF, 0, False, HVACAction.OFF),
        (VThermHvacMode_OFF, 40, False, None),
        (VThermHvacMode_UNKNOWN, 40, False, None),
        (VThermHvacMode_UNAVAILABLE, 0, False, None),
        (VThermHvacMode_AUTO, 40, False, HVACAction.HEATING),
        (VThermHvacMode_HEAT_COOL, 40, True, HVACAction.COOLING),
    ],
)
def test_direct_valve_action_uses_its_paired_climate_mode(
    climate_mode, opening, ac_mode, expected_action
):
    """Estimate valve action from its paired climate and configured direction."""
    valve = _mock_regulated_valve("number.opening", climate_mode, opening)
    thermostat = _mock_direct_valve_thermostat(
        [valve], hvac_mode=VThermHvacMode_OFF, ac_mode=ac_mode
    )

    assert (
        ThermostatOverClimateValve.calculate_hvac_action(thermostat)
        == expected_action
    )


def test_direct_valve_actions_conflict_across_opposite_directions():
    """Open valves paired with opposing climate modes yield an unknown action."""
    thermostat = _mock_direct_valve_thermostat(
        [
            _mock_regulated_valve("number.heating", VThermHvacMode_HEAT, 40),
            _mock_regulated_valve("number.cooling", VThermHvacMode_COOL, 40),
        ]
    )

    assert ThermostatOverClimateValve.calculate_hvac_action(thermostat) is None


@pytest.mark.parametrize("observed_active", [False, None, True])
@pytest.mark.parametrize("closed_target", [0, 12])
async def test_valve_off_discards_previous_opening_target(observed_active, closed_target):
    """OFF clears stale opening targets and repair maintains the configured closure."""
    now = datetime.now()
    valve = MagicMock(spec=UnderlyingValve)
    valve._thermostat = MagicMock(now=now)
    valve._entity_id = "number.mock_opening_degree"
    valve._repair_wait_sec = None
    valve.is_initialized = True
    valve._hvac_mode = VThermHvacMode_HEAT
    valve._percent_open = 60
    valve._raw_percent_open = 60
    valve._last_sent_opening_value = 60
    valve._last_command_sent_datetime = now - timedelta(seconds=2)
    valve._get_controlled_percent.return_value = closed_target
    valve.send_value_to_number = AsyncMock()
    valve.turn_off = lambda: UnderlyingValve.turn_off(valve)
    valve.send_percent_open = lambda **kwargs: UnderlyingValve.send_percent_open(valve, **kwargs)
    active_state = PropertyMock(return_value=observed_active)
    type(valve).is_device_active = active_state
    current_opening = PropertyMock(return_value=closed_target)
    type(valve).current_valve_opening = current_opening

    try:
        assert await UnderlyingValve.set_hvac_mode(valve, VThermHvacMode_OFF) is True
        assert valve._percent_open == closed_target
        assert valve._raw_percent_open == 0
        valve._get_controlled_percent.assert_called_once_with(0)
        if observed_active:
            valve.send_value_to_number.assert_awaited_once_with(valve._entity_id, closed_target)
        else:
            valve.send_value_to_number.assert_not_awaited()
            assert valve._last_sent_opening_value == 60

        valve.send_value_to_number.reset_mock()
        active_state.return_value = False
        assert await UnderlyingValve.set_hvac_mode(valve, VThermHvacMode_OFF) is False
        assert await UnderlyingValve.check_and_repair(valve) is False
        valve.send_value_to_number.assert_not_awaited()

        current_opening.return_value = 60
        active_state.return_value = True
        assert await UnderlyingValve.check_and_repair(valve) is True
        valve.send_value_to_number.assert_awaited_once_with(valve._entity_id, closed_target)
        assert valve._last_sent_opening_value == closed_target
    finally:
        del type(valve).is_device_active
        del type(valve).current_valve_opening


@pytest.mark.parametrize("max_closing_degree", [100, 88])
@pytest.mark.parametrize("observed_active", [False, True])
async def test_valve_regulation_off_does_not_repeat_closed_commands(hass: HomeAssistant, max_closing_degree, observed_active):
    """Repeated OFF and repair leave a closed regulated valve and its climate alone."""
    now = datetime.now()
    thermostat = MagicMock(now=now)
    thermostat.external_manager = ExternalManager(thermostat)
    climate = MagicMock()
    climate.set_hvac_mode = AsyncMock()
    valve = UnderlyingValveRegulation(
        hass,
        thermostat,
        "number.mock_opening_degree",
        "number.mock_closing_degree",
        climate,
        max_closing_degree=max_closing_degree,
    )
    valve._is_initialized = True
    valve._hvac_mode = VThermHvacMode_HEAT
    valve._percent_open = 60
    valve._raw_percent_open = 60
    valve._last_sent_opening_value = 60
    valve._last_command_sent_datetime = now - timedelta(seconds=3)
    valve.send_value_to_number = AsyncMock()
    valve._notify_valve_command = AsyncMock()
    closed_opening = 100 - max_closing_degree
    valve._state_manager.get_state = MagicMock(return_value=State(valve.entity_id, str(60 if observed_active else closed_opening)))

    assert await valve.set_hvac_mode(VThermHvacMode_OFF) is True
    assert valve._percent_open == 0
    assert valve._raw_percent_open == 0
    if observed_active:
        assert valve.send_value_to_number.await_args_list == [
            call("number.mock_opening_degree", closed_opening),
            call("number.mock_closing_degree", max_closing_degree),
        ]
        climate.set_hvac_mode.assert_awaited_once_with(VThermHvacMode_OFF)
    else:
        valve.send_value_to_number.assert_not_awaited()
        climate.set_hvac_mode.assert_not_awaited()
        assert valve._last_sent_opening_value == 60

    valve.send_value_to_number.reset_mock()
    climate.set_hvac_mode.reset_mock()
    valve._state_manager.get_state.return_value = State(valve.entity_id, str(closed_opening))
    for _ in range(3):
        assert await valve.set_hvac_mode(VThermHvacMode_OFF) is False
        assert await valve.check_and_repair() is False
    valve.send_value_to_number.assert_not_awaited()
    climate.set_hvac_mode.assert_not_awaited()

    valve._state_manager.get_state.return_value = State(valve.entity_id, "60")
    assert await valve.check_and_repair() is True
    assert valve.send_value_to_number.await_args_list == [
        call("number.mock_opening_degree", closed_opening),
        call("number.mock_closing_degree", max_closing_degree),
    ]
    climate.set_hvac_mode.assert_not_awaited()


@pytest.mark.parametrize("observed_active", [False, None])
async def test_valve_off_before_initialization(observed_active):
    """OFF does not calculate a closure before the valve bounds are initialized."""
    valve = MagicMock(spec=UnderlyingValve)
    valve.is_initialized = False
    valve._hvac_mode = None
    valve.turn_off = AsyncMock()
    type(valve).is_device_active = PropertyMock(return_value=observed_active)

    try:
        assert await UnderlyingValve.set_hvac_mode(valve, VThermHvacMode_OFF) is True
        valve.turn_off.assert_not_awaited()
        valve._get_controlled_percent.assert_not_called()
    finally:
        del type(valve).is_device_active


async def test_valve_direct_repair_does_not_wait_for_last_command():
    """A direct check does not apply the manager's command grace period."""
    now = datetime.now()
    thermostat = MagicMock()
    thermostat.now = now
    valve = MagicMock(spec=UnderlyingValve)
    valve._thermostat = thermostat
    valve._hvac_mode = VThermHvacMode_HEAT
    valve._last_sent_opening_value = 40
    valve._repair_wait_sec = None
    valve._last_command_sent_datetime = now
    valve.send_percent_open = AsyncMock()
    type(valve).current_valve_opening = PropertyMock(return_value=10)

    try:
        assert await UnderlyingValve.check_and_repair(valve) is True
        valve.send_percent_open.assert_called_once()
    finally:
        del type(valve).current_valve_opening


@pytest.mark.parametrize("regulated", [False, True])
@pytest.mark.parametrize("observed, expected_repair", [(39.5, False), (40.5, False), (39.49, True), (40.51, True), (None, False)])
async def test_valve_repair_opening_tolerance(hass: HomeAssistant, regulated, observed, expected_repair):
    """Both valve types retain the half-percent tolerance and missing-state protection."""
    thermostat = MagicMock(now=datetime.now(timezone.utc))
    if regulated:
        climate = UnderlyingClimate(hass, thermostat, "climate.test")
        valve = UnderlyingValveRegulation(hass, thermostat, "number.opening", None, climate)
    else:
        valve = UnderlyingValve(hass, thermostat, "number.opening")
    valve._hvac_mode = VThermHvacMode_HEAT
    valve._percent_open = 40
    valve._last_sent_opening_value = 40
    valve._state_manager.get_state = MagicMock(return_value=State(valve.entity_id, str(observed)) if observed is not None else None)
    with patch.object(valve, "send_percent_open", new=AsyncMock()) as send:
        assert await valve.check_and_repair() is expected_repair
        assert send.await_count == int(expected_repair)


@pytest.mark.parametrize("opening_success, closing_success", [(True, True), (True, False), (False, True), (False, False)])
async def test_valve_pair_service_timestamps_are_independent(hass: HomeAssistant, opening_success, closing_success):
    """Each successful pair member timestamps the valve, independently of its climate."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(now=now, name="thermostat", is_ready=True)
    thermostat.external_manager = ExternalManager(thermostat)
    climate = UnderlyingClimate(hass, thermostat, "climate.test")
    valve = UnderlyingValveRegulation(hass, thermostat, "number.opening", "number.closing", climate)
    valve._percent_open = 40
    original = valve.last_command_sent_datetime
    climate_original = climate.last_command_sent_datetime
    outcomes = iter((opening_success, closing_success))
    calls = []

    async def send(*args, **kwargs):
        calls.append(args[5]["entity_id"])
        thermostat.now = now + timedelta(seconds=len(calls))
        if not next(outcomes):
            raise RuntimeError("service failure")

    with patch("homeassistant.core.ServiceRegistry.async_call", new=AsyncMock(side_effect=send)):
        await valve.send_percent_open()
    assert calls == ["number.opening", "number.closing"]
    expected = now + timedelta(seconds=2 if closing_success else 1) if opening_success or closing_success else original
    assert valve.last_command_sent_datetime == expected
    assert climate.last_command_sent_datetime == climate_original

    thermostat.all_underlying_entities = [climate, valve]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    with patch.object(climate, "check_and_repair", new=AsyncMock(return_value=False)) as climate_check, patch.object(
        valve, "check_and_repair", new=AsyncMock(return_value=False)
    ) as valve_check:
        assert await manager.check_and_repair() is False
        climate_check.assert_awaited_once()
        assert valve_check.await_count == int(not opening_success and not closing_success)


async def test_valve_without_closing_and_hook_failure_preserves_send(hass: HomeAssistant):
    """A single successful opening remains timestamped if the later hook fails."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(now=now)
    thermostat.external_manager = ExternalManager(thermostat)
    climate = UnderlyingClimate(hass, thermostat, "climate.test")
    valve = UnderlyingValveRegulation(hass, thermostat, "number.opening", None, climate)
    valve._percent_open = 40
    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service, patch.object(
        valve, "_notify_valve_command", new=AsyncMock(side_effect=RuntimeError("hook"))
    ):
        with pytest.raises(RuntimeError, match="hook"):
            await valve.send_percent_open()
    assert service.await_count == 1
    assert valve.last_command_sent_datetime == now
    assert climate.last_command_sent_datetime != now


def _valve_command_entry(dtemp: float) -> MockConfigEntry:
    """Build an over_climate_valve config with a 2 min regulation period."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        version=2,
        minor_version=2,
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: dtemp,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_OPENING_DEGREE_LIST: ["number.mock_opening_degree"],
            CONF_CLOSING_DEGREE_LIST: ["number.mock_closing_degree"],
            CONF_SYNC_ENTITY_LIST: ["number.mock_offset_calibration"],
            CONF_SYNC_WITH_CALIBRATION: True,
            CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
        }
        | MOCK_DEFAULT_CENTRAL_CONFIG
        | MOCK_ADVANCED_CONFIG,
    )


def _sent_valve_percent(vtherm: ThermostatOverClimateValve) -> int | None:
    """Raw valve percent last applied by the valve underlying."""
    return vtherm._underlyings_valve_regulation[0]._raw_percent_open


async def _create_heating_valve_vtherm(hass: HomeAssistant, dtemp: float, now: datetime):
    """Create an over_climate_valve VTherm heating at 40% (18 vs 19, ext 18)."""
    fake_underlying_climate: MockClimate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName")
    fake_opening_degree = await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=40, min=0, max=100, step=1)
    await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=60, min=0, max=100, step=1)
    await create_and_register_mock_number(hass, "mock_offset_calibration", "MockOffsetCalibration", value=0, min=-12, max=12, step=0.1)

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"):
        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, _valve_command_entry(dtemp), "climate.theoverclimatemockname")
        assert isinstance(vtherm, ThermostatOverClimateValve)
        vtherm._set_now(now)
        await set_all_climate_preset_temp(hass, vtherm, default_temperatures, "theoverclimatemockname")
        fake_underlying_climate.set_current_temperature(18)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()

        now = now + timedelta(minutes=3)
        vtherm._set_now(now)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()

    assert vtherm.valve_open_percent == 40  # 0.3*1 + 0.1*1
    assert _sent_valve_percent(vtherm) == 40
    assert vtherm.cycle_scheduler.is_valve_mode is True
    assert vtherm.cycle_scheduler.is_cycle_running is True
    return vtherm, fake_opening_degree, now


@pytest.mark.parametrize(
    "target, sent",
    [
        (19.3, 19.5),  # a target finer than the device step
        (21.900000000000002, 22.0),  # 21.9 as sent by the dashboard tile with a 0.1 step
    ],
)
async def test_over_climate_valve_target_adapted_to_device_step_is_not_resent(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, target, sent):
    """The device receives the target adapted to its step, so the next regulations must not send the same value again"""
    fake_temp_sensor.set_native_value(18)
    fake_ext_temp_sensor.set_native_value(18)
    now: datetime = datetime.now(tz=get_tz(hass))

    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", step=0.5)
    await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=40, min=0, max=100, step=1)
    await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=60, min=0, max=100, step=1)
    await create_and_register_mock_number(hass, "mock_offset_calibration", "MockOffsetCalibration", value=0, min=-12, max=12, step=0.1)

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"):
        vtherm: ThermostatOverClimateValve = await create_thermostat(hass, _valve_command_entry(5), "climate.theoverclimatemockname")
        assert isinstance(vtherm, ThermostatOverClimateValve)
        vtherm._set_now(now)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()

        now = now + timedelta(minutes=3)
        vtherm._set_now(now)
        await vtherm.async_set_temperature(temperature=target)
        await hass.async_block_till_done()

    under: UnderlyingClimate = vtherm._underlyings[0]
    assert under.last_sent_temperature == sent

    # 1. the regulation periods that follow do not send the same setpoint again
    with patch.object(UnderlyingClimate, "set_temperature") as mock_set_temperature:
        for _ in range(3):
            now = now + timedelta(minutes=3)
            vtherm._set_now(now)
            await vtherm._send_regulated_temperature()

        mock_set_temperature.assert_not_called()

    # 2. a target that changes the value received by the device is still sent
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"):
        now = now + timedelta(minutes=3)
        vtherm._set_now(now)
        await vtherm.async_set_temperature(temperature=sent + 1)
        await hass.async_block_till_done()

    assert under.last_sent_temperature == sent + 1

    vtherm.remove_thermostat()
    await hass.async_block_till_done()


async def test_over_climate_valve_follows_cycle_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """The valve follows the command given to start_cycle (e.g. by a plugin algorithm),
    without any recalculate, and the cycle callbacks report the retained value."""
    fake_temp_sensor.set_native_value(18)
    fake_ext_temp_sensor.set_native_value(18)
    now: datetime = datetime.now(tz=get_tz(hass))

    vtherm, fake_opening_degree, now = await _create_heating_valve_vtherm(hass, 5, now)
    scheduler = vtherm.cycle_scheduler

    started: list[dict] = []
    ended: list[dict] = []

    async def on_start(**kwargs):
        started.append(kwargs)

    async def on_end(**kwargs):
        ended.append(kwargs)

    scheduler.register_cycle_start_callback(on_start)
    scheduler.register_cycle_end_callback(on_end)

    with patch.object(ThermostatOverClimateValve, "recalculate") as mock_recalculate, patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"):
        # 1. a new master cycle applies the rounded command
        opening_40 = fake_opening_degree.native_value
        now = now + timedelta(minutes=3)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.7234, force=True)
        await hass.async_block_till_done()

        assert vtherm.valve_open_percent == 72
        assert _sent_valve_percent(vtherm) == 72
        opening_72 = fake_opening_degree.native_value
        assert opening_72 > opening_40
        assert started[-1]["on_percent"] == pytest.approx(0.72)

        # 2. a running-cycle update within the regulation period is deferred
        now = now + timedelta(minutes=1)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.30, force=False)
        await hass.async_block_till_done()

        assert vtherm.valve_open_percent == 72
        assert _sent_valve_percent(vtherm) == 72
        assert fake_opening_degree.native_value == opening_72
        assert vtherm.is_recalculate_scheduled is True
        # the deferred recalculation timer is not part of this test
        vtherm.stop_recalculate_later()

        # 3. dpercent (5%) retains the valve, the callbacks and e_eff report the retained value
        scheduler._cycle_start_time -= 60
        now = now + timedelta(minutes=2)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.7449, force=True)
        await hass.async_block_till_done()

        assert ended[-1]["e_eff"] == pytest.approx(0.72)
        assert vtherm.valve_open_percent == 72
        assert _sent_valve_percent(vtherm) == 72
        assert fake_opening_degree.native_value == opening_72
        assert started[-1]["on_percent"] == pytest.approx(0.72)
        nb_started = len(started)

        # 4. the same update after the regulation period moves the valve in the running cycle
        now = now + timedelta(minutes=1)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.30, force=False)
        await hass.async_block_till_done()

        assert vtherm.valve_open_percent == 30
        assert _sent_valve_percent(vtherm) == 30
        assert fake_opening_degree.native_value < opening_72
        assert len(started) == nb_started  # same master cycle
        assert scheduler._valve_cycle_trace[-1][1] == pytest.approx(0.30)

        mock_recalculate.assert_not_called()

    vtherm.remove_thermostat()
    await hass.async_block_till_done()


async def test_over_climate_valve_command_receipts(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Applied-command receipts report the valve opening retained by over_climate_valve."""
    fake_temp_sensor.set_native_value(18)
    fake_ext_temp_sensor.set_native_value(18)
    now: datetime = datetime.now(tz=get_tz(hass))

    vtherm, _, now = await _create_heating_valve_vtherm(hass, 5, now)
    scheduler = vtherm.cycle_scheduler

    receipts: list[AppliedCommandReceipt] = []

    async def on_receipt(receipt: AppliedCommandReceipt):
        receipts.append(receipt)

    remove = scheduler.register_command_receipt_callback(on_receipt)

    with patch.object(ThermostatOverClimateValve, "recalculate"), patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"):
        # 1. a master cycle start reports the rounded opening
        now = now + timedelta(minutes=3)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.7234, force=True, request_id=1)

        receipt = receipts[-1]
        assert receipt.kind == CommandReceiptKind.CYCLE_START
        assert receipt.request_id == 1
        assert receipt.requested_on_percent == pytest.approx(0.7234)
        assert receipt.applied_on_percent == pytest.approx(0.72)
        assert receipt.alterations == frozenset()

        # 2. a running-cycle update within the regulation period is retained
        now = now + timedelta(minutes=1)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.30, force=False, request_id=2)
        vtherm.stop_recalculate_later()

        receipt = receipts[-1]
        assert receipt.kind == CommandReceiptKind.UPDATE
        assert receipt.request_id == 2
        assert receipt.applied_on_percent == pytest.approx(0.72)
        assert receipt.alterations == frozenset({CommandAlteration.VALVE_RETAINED})

        # 3. after the regulation period the update is applied, then confirmed when unchanged
        now = now + timedelta(minutes=2)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.30, force=False, request_id=3)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.30, force=False, request_id=4)

        assert vtherm.valve_open_percent == 30
        for receipt, request_id in zip(receipts[-2:], (3, 4)):
            assert receipt.kind == CommandReceiptKind.UPDATE
            assert receipt.request_id == request_id
            assert receipt.applied_on_percent == pytest.approx(0.30)
            assert receipt.alterations == frozenset()

        # 4. dpercent (5%) retains the valve, the automatic restart keeps the alteration
        now = now + timedelta(minutes=2)
        vtherm._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.33, force=False, request_id=5)
        assert receipts[-1].alterations == frozenset({CommandAlteration.VALVE_RETAINED})

        scheduler._cycle_start_time -= 300
        await scheduler._on_master_cycle_end(None)

        receipt = receipts[-1]
        assert receipt.kind == CommandReceiptKind.CYCLE_START
        assert receipt.is_repeat is True
        assert receipt.request_id == 5
        assert receipt.requested_on_percent == pytest.approx(0.33)
        assert receipt.applied_on_percent == pytest.approx(0.30)
        assert receipt.alterations == frozenset({CommandAlteration.VALVE_RETAINED})

    remove()
    vtherm.remove_thermostat()
    await hass.async_block_till_done()


async def test_over_climate_valve_period_keeps_deferred_recalculate(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """A temperature change within the regulation period keeps the deferred
    recalculation scheduled after the control cycle (TPI)."""
    fake_temp_sensor.set_native_value(18)
    fake_ext_temp_sensor.set_native_value(18)
    now: datetime = datetime.now(tz=get_tz(hass))

    vtherm, fake_opening_degree, now = await _create_heating_valve_vtherm(hass, 0.5, now)

    deferred_callback: Callable | None = None

    def mock_async_call_later(_hass, delay, action):
        nonlocal deferred_callback
        deferred_callback = action
        return MagicMock()

    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ), patch(
        "custom_components.versatile_thermostat.thermostat_climate_valve.async_call_later",
        side_effect=mock_async_call_later,
    ):
        now = now + timedelta(minutes=1)
        vtherm._set_now(now)
        await send_temperature_change_event(vtherm, 17, now, True)
        await hass.async_block_till_done()

        assert vtherm.current_temperature == 17
        assert vtherm.valve_open_percent == 40
        assert _sent_valve_percent(vtherm) == 40
        opening_40 = fake_opening_degree.native_value
        assert vtherm.is_recalculate_scheduled is True
        # nothing was applied yet: the recalculation only runs when the timer fires
        assert deferred_callback is not None

        # the deferred recalculation applies the new TPI value once the period is over
        now = now + timedelta(minutes=2)
        vtherm._set_now(now)
        await deferred_callback(now)  # pylint: disable=not-callable
        await hass.async_block_till_done()

        assert vtherm.valve_open_percent == 70  # 0.3*2 + 0.1*1
        assert _sent_valve_percent(vtherm) == 70
        assert fake_opening_degree.native_value > opening_40

    vtherm.remove_thermostat()
    await hass.async_block_till_done()


def _valve_underlying(last_sent_temperature: float, clamp=None, is_mode_pending: bool = False) -> SimpleNamespace:
    """Build the minimal underlying climate used by the valve setpoint tests"""
    under = SimpleNamespace(
        entity_id="climate.trv",
        is_initialized=True,
        is_mode_pending=is_mode_pending,
        last_sent_temperature=last_sent_temperature,
        underlying_target_temperature=last_sent_temperature,
        clamp_sent_value=clamp if clamp is not None else (lambda value: value),
        set_temperature=AsyncMock(),
    )
    return under


def _valve_vtherm(under: SimpleNamespace, target_temperature: float) -> MagicMock:
    """Build the minimal over_climate_valve thermostat driving one underlying climate"""
    vtherm = MagicMock()
    vtherm.target_temperature = target_temperature
    vtherm.vtherm_hvac_mode = VThermHvacMode_HEAT
    vtherm._underlyings = [under]
    vtherm._underlyings_valve_regulation = []
    vtherm._attr_max_temp = 30
    vtherm._attr_min_temp = 7
    return vtherm


async def test_over_climate_valve_does_not_resend_a_setpoint_the_device_already_received():
    """A setpoint the device already received is not sent again, even on a forced cycle"""
    under = _valve_underlying(last_sent_temperature=19.0)
    vtherm = _valve_vtherm(under, target_temperature=19.0)

    await ThermostatOverClimateValve._send_regulated_temperature(vtherm, force=True)

    under.set_temperature.assert_not_awaited()


async def test_over_climate_valve_sends_a_setpoint_rounded_to_the_device_step():
    """A target the device rounds to the setpoint it already holds is not sent again"""
    under = _valve_underlying(
        last_sent_temperature=22.5,
        clamp=lambda value: round(value * 2) / 2,
    )
    vtherm = _valve_vtherm(under, target_temperature=22.3)

    await ThermostatOverClimateValve._send_regulated_temperature(vtherm, force=True)

    under.set_temperature.assert_not_awaited()


async def test_over_climate_valve_sends_an_unchanged_setpoint_when_a_mode_is_pending():
    """A pending heat/cool travels with the setpoint, so it is sent even when the device already received it"""
    under = _valve_underlying(last_sent_temperature=19.0, is_mode_pending=True)
    vtherm = _valve_vtherm(under, target_temperature=19.0)

    await ThermostatOverClimateValve._send_regulated_temperature(vtherm, force=True)

    under.set_temperature.assert_awaited_once_with(19.0, 30, 7, command_cause=None)


async def test_over_climate_valve_sends_a_new_setpoint():
    """A setpoint the device does not hold is sent, on the target the VTherm computed"""
    under = _valve_underlying(last_sent_temperature=20.5)
    vtherm = _valve_vtherm(under, target_temperature=19.0)

    await ThermostatOverClimateValve._send_regulated_temperature(vtherm, force=True)

    under.set_temperature.assert_awaited_once_with(19.0, 30, 7, command_cause=None)
