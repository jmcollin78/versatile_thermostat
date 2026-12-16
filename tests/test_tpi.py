""" Test the TPI algorithm """

import pytest
from unittest.mock import AsyncMock

from homeassistant.exceptions import ServiceValidationError
from homeassistant.components.climate import ClimateEntityFeature

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.prop_algo_tpi import TpiAlgorithm
from custom_components.versatile_thermostat.const import PROPORTIONAL_FUNCTION_TPI
from custom_components.versatile_thermostat.cycle_scheduler import calculate_cycle_times
from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .test_inhibition import climate_entry


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_tpi_calculation(
    hass: HomeAssistant, skip_hass_states_is_state: None
):  # pylint: disable=unused-argument
    """Test the TPI calculation"""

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
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            # CONF_DEVICE_POWER: 100,
        },
    )

    entity: BaseThermostat = await create_thermostat(
        hass, entry, "climate.theoverswitchmockname"
    )
    assert entity
    assert entity._prop_algorithm  # pylint: disable=protected-access

    tpi_algo: TpiAlgorithm = entity._prop_algorithm  # pylint: disable=protected-access
    assert tpi_algo

    tpi_algo.calculate(15, 10, 7, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 1
    assert tpi_algo.calculated_on_percent == 1
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 300
    assert off_sec == 0
    assert entity.power_manager.mean_cycle_power is None  # no device power configured

    tpi_algo.calculate(15, 14, 5, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.4
    assert tpi_algo.calculated_on_percent == 0.4
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 120
    assert off_sec == 180

    # Test minimal activation delay
    tpi_algo.calculate(15, 14.7, 15, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.09
    assert tpi_algo.calculated_on_percent == 0.09
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 0
    assert off_sec == 300

    tpi_algo.calculate(25, 30, 35, 0, VThermHvacMode_COOL)
    assert tpi_algo.on_percent == 1
    assert tpi_algo.calculated_on_percent == 1
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 300
    assert off_sec == 0
    assert entity.power_manager.mean_cycle_power is None  # no device power configured

    # For OFF mode, all values are forced to zero so that apparent power will be zero.
    tpi_algo.calculate(15, 10, 7, 0, VThermHvacMode_OFF)
    assert tpi_algo.on_percent == 0
    assert tpi_algo.calculated_on_percent == 0
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 0
    assert off_sec == 300


    # For SLEEP mode, all values are forced to zero so that apparent power will be zero.
    tpi_algo.calculate(15, 10, 7, 0, VThermHvacMode_SLEEP)
    assert tpi_algo.on_percent == 0
    assert tpi_algo.calculated_on_percent == 0
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 0
    assert off_sec == 300

    # When current_temp is None, on_percent returns None (temperature unavailable).
    # calculated_on_percent is still 0 (used for display). Callers must treat None
    # as "temperature unknown — preserve current switch state" (see bug 1884).
    tpi_algo.calculate(15, None, 7, 0, VThermHvacMode_OFF)
    assert tpi_algo.on_percent is None
    assert tpi_algo.calculated_on_percent == 0
    # When passing on_percent to calculate_cycle_times, use 0 as fallback since
    # the scheduler skips the cycle when on_percent is None.
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent or 0, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 0
    assert off_sec == 300

    # Test the max_on_percent clamping calculations
    tpi_algo._max_on_percent = 0.8

    # no clamping
    tpi_algo.calculate(15, 14.7, 15, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.09
    assert tpi_algo.calculated_on_percent == 0.09
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 0
    assert off_sec == 300

    # no clamping  (calculated_on_percent = 0.79)
    tpi_algo.calculate(15, 12.5, 11, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.79
    assert tpi_algo.calculated_on_percent == 0.79
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 237
    assert off_sec == 63

    # clamping to 80%  (calculated_on_percent = 1)
    tpi_algo.calculate(15, 10, 7, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.8 # should be clamped to 80%
    assert tpi_algo.calculated_on_percent == 0.8 # calculated percentage should NOT be affected by clamping -> NOW IT IS
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 240 # capped at 80%
    assert off_sec == 60

    # clamping to 80%  (calculated_on_percent = 0.81)
    tpi_algo.calculate(15, 12.5, 9, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.80 # should be clamped to 80%
    assert tpi_algo.calculated_on_percent == 0.80 # calculated percentage should NOT be affected by clamping -> NOW IT IS
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 240 # capped at 80%
    assert off_sec == 60


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_minimal_deactivation_delay(
    hass: HomeAssistant, skip_hass_states_is_state: None
):  # pylint: disable=unused-argument
    """Test the minimal deactivation delay"""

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
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 60,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        },
    )

    entity: BaseThermostat = await create_thermostat(
        hass, entry, "climate.theoverswitchmockname"
    )
    assert entity
    assert entity._prop_algorithm  # pylint: disable=protected-access

    tpi_algo: TpiAlgorithm = entity._prop_algorithm  # pylint: disable=protected-access
    assert tpi_algo

    # off_time is less than minimal_deactivation_delay
    tpi_algo.calculate(9, 6, 10, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.89
    assert tpi_algo.calculated_on_percent == 0.89
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 300
    assert off_sec == 0

    # off_time is less than minimal_deactivation_delay
    tpi_algo.calculate(6, 0, 104, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.82
    assert tpi_algo.calculated_on_percent == 0.82
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 300
    assert off_sec == 0

    # off_time is exactly minimal_deactivation_delay
    tpi_algo.calculate(10, 8, -10, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.8
    assert tpi_algo.calculated_on_percent == 0.8
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 240
    assert off_sec == 60  # Equal to minimal_deactivation_delay

    # off_time is greater than minimal_deactivation_delay
    tpi_algo.calculate(10, 9, 0, 0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.4
    assert tpi_algo.calculated_on_percent == 0.4
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 120
    assert off_sec == 180


    # with cooling mode
    tpi_algo.calculate(10, 10, 90, 0, VThermHvacMode_COOL)
    assert tpi_algo.on_percent == 0.8
    assert tpi_algo.calculated_on_percent == 0.8
    on_sec, off_sec, _ = calculate_cycle_times(tpi_algo.on_percent, entity.cycle_min, entity.minimal_activation_delay, entity.minimal_deactivation_delay)
    assert on_sec == 240
    assert off_sec == 60


def test_wrong_tpi_parameters():
    """The TPI algorithm refuses a missing coefficient or a missing VTherm entity id"""

    algo = TpiAlgorithm(0.6, 0.01, "entity_id")
    assert algo

    with pytest.raises(TypeError):
        TpiAlgorithm(0.6, None, "entity_id")

    with pytest.raises(TypeError):
        TpiAlgorithm(0.6, 0.00001, None)


@pytest.mark.parametrize(
    # fmt: off
        "tpi_threshold_low, tpi_threshold_high, target_temp, current_temp, ext_current_temp, slope, hvac_mode,    expected_on_percent",
    [
        ## HEAT mode
        # temp < target, No thresholds
        (0.0,               0.0,                15,          14,           0,                0,     VThermHvacMode_HEAT, 0.25), #  0.1 + 0,15
        # temp > target, no thresholds, no slope
        (0.0,               0.0,                14,          15,           0,                0,     VThermHvacMode_HEAT, 0.04), # -0.1 + 0,14
        # Below high threshold (no effect)
        (0.5,               1.1,                14,          15,           0,                1,     VThermHvacMode_HEAT, 0.04),
        # Above high threshold (clamp to 0)
        (0.5,               0.9,                14,          15,           0,                1,     VThermHvacMode_HEAT, 0.0),
        # Between low and high thresholds without having been above high (no effect, the slope is not used)
        (0.5,               1.1,                14,          15,           0,               -1,     VThermHvacMode_HEAT, 0.04),
        # Below low threshold (no effect)
        (1.1,               2.0,                14,          15,           0,               -1,     VThermHvacMode_HEAT, 0.04),
        # Above low negative threshold but below high threshold (no effect)
        (-1,                2.0,                15,          14.1,         0,               -1,     VThermHvacMode_HEAT, 0.24),
        # Overshoot exactly on the high threshold is not above it (no cut, 0.04 uncut)
        (0.5,               1.0,                14,          15,           0,                1,     VThermHvacMode_HEAT, 0.04),
        # Overshoot just above the high threshold with a positive uncut value (cut to 0)
        (0.5,               1.0,                14,          15.1,         0,                1,     VThermHvacMode_HEAT, 0.0),
        ## COOL mode
        # temp > target, No thresholds
        (0.0,               0.0,                14,          15,          29,                0,     VThermHvacMode_COOL, 0.25), #  0.1 + 0,15
        # temp < target, no thresholds, no slope
        (0.0,               0.0,                15,          14,          29,                0,     VThermHvacMode_COOL, 0.04), # -0.1 + 0,14
        # Below high threshold (no effect)
        (0.5,               1.1,                15,          14,          29,               -1,     VThermHvacMode_COOL, 0.04),
        # Above high threshold (clamp to 0)
        (0.5,               0.9,                15,          14,          29,               -1,     VThermHvacMode_COOL, 0.0),
        # Between low and high thresholds without having been above high (no effect, the slope is not used)
        (0.5,               1.1,                15,          14,          29,                1,     VThermHvacMode_COOL, 0.04),
        # Below low threshold (no effect)
        (1.1,               2,                  15,          14,          29,                1,     VThermHvacMode_COOL, 0.04),
        # Above high threshold with a negative low threshold. The uncut value is
        # +0.03 (0.1 * -2.1 + 0.01 * 24) so only the cut explains the 0.
        (-1,                2.0,                14,          16.1,        -10,              1,      VThermHvacMode_HEAT, 0.0),
        # Overshoot exactly on the high threshold in cool mode (no cut, 0.04 uncut)
        (0.5,               1.0,                15,          14,          29,               -1,     VThermHvacMode_COOL, 0.04),

    ],
    # fmt: on
)
async def test_prop_algorithm_thresholds(
    hass,
    tpi_threshold_low,
    tpi_threshold_high,
    target_temp,
    current_temp,
    ext_current_temp,
    slope,
    hvac_mode,
    expected_on_percent,
):
    """Test TpiAlgorithm on_percent clamping to min/max thresholds."""
    tpi_algo: TpiAlgorithm = TpiAlgorithm(
        0.1,
        0.01,
        "test_entity_id",
        max_on_percent=None,
        tpi_threshold_low=tpi_threshold_low,
        tpi_threshold_high=tpi_threshold_high,
    )

    # Call the calculate
    tpi_algo.calculate(target_temp, current_temp, ext_current_temp, slope, hvac_mode)

    assert tpi_algo.on_percent == expected_on_percent


async def test_prop_algorithm_thresholds_hysteresis(hass):
    """Test that the threshold cut is kept between the thresholds whatever the slope,
    released below the low threshold and reset on hvac mode change."""
    tpi_algo: TpiAlgorithm = TpiAlgorithm(
        0.1,
        0.01,
        "test_entity_id",
        max_on_percent=None,
        tpi_threshold_low=0.2,
        tpi_threshold_high=0.5,
    )
    target, ext = 19.5, 9.5

    # Above the high threshold: cut
    tpi_algo.calculate(target, 20.1, ext, 0.1, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.0

    # Still above the high threshold, slope is 0 (no new measurement): cut kept
    tpi_algo.calculate(target, 20.1, ext, 0.0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.0

    # Between the thresholds with any slope: cut kept
    for slope in (-0.1, 0.0, -0.0, 0.1, None):
        tpi_algo.calculate(target, 19.8, ext, slope, VThermHvacMode_HEAT)
        assert tpi_algo.on_percent == 0.0

    # Below the low threshold: released (0.1 * 0 + 0.01 * 10)
    tpi_algo.calculate(target, 19.5, ext, -0.1, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.1

    # Back between the thresholds without going above high: not cut (0.1 * -0.4 + 0.01 * 10)
    tpi_algo.calculate(target, 19.9, ext, 0.1, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.06

    # Cut again above high, then a hvac mode change resets the state
    tpi_algo.calculate(target, 20.1, ext, 0.1, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.0
    tpi_algo.calculate(target, 19.9, ext, 0.0, VThermHvacMode_OFF)
    assert tpi_algo.on_percent == 0.0
    tpi_algo.calculate(target, 19.9, ext, 0.0, VThermHvacMode_HEAT)
    assert tpi_algo.on_percent == 0.06


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_service_set_tpi_parameters(hass: HomeAssistant, skip_hass_states_is_state, skip_turn_on_off_heater, fake_underlying_switch: MockSwitch):
    """Test the set_tpi_parameters service to change TPI coefficients and verify on_percent changes"""
    # Initialize a VTherm over_switch with default TPI parameters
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
            "eco_temp": 17,
            "comfort_temp": 18,
            "boost_temp": 19,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 30,
            CONF_TPI_THRESHOLD_LOW: 0.0,
            CONF_TPI_THRESHOLD_HIGH: 0.0,
        },
    )

    entity: BaseThermostat = await create_thermostat(hass, entry, "climate.theoverswitchmockname")
    assert entity

    # Set initial temperature and external temperature
    tz = get_tz(hass)  # Get timezone for datetime creation
    now: datetime = datetime.now(tz=tz)

    await send_temperature_change_event(entity, 15, now)
    await send_ext_temperature_change_event(entity, 5, now)
    await hass.async_block_till_done()

    # Activate the VTherm with a preset and mode
    assert entity.hvac_mode is HVACMode.OFF
    assert entity.vtherm_preset_mode is VThermPreset.NONE
    assert entity.target_temperature == 15.0  # temp min

    # Set hvac_mode to HEAT
    await entity.async_set_hvac_mode(HVACMode.HEAT)
    await entity.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()

    assert entity.hvac_mode is HVACMode.HEAT
    assert entity.vtherm_preset_mode == VThermPreset.COMFORT
    assert entity.target_temperature == 18

    # Force a temperature update to trigger TPI calculation
    await send_temperature_change_event(entity, 17, now)
    await send_ext_temperature_change_event(entity, 17, now)
    await hass.async_block_till_done()

    # 1. Get the initial on_percent (should be calculated with default TPI coefficients)
    initial_on_percent = entity.proportional_algorithm.on_percent
    assert initial_on_percent is not None
    assert initial_on_percent > 0  # Should be heating since temp is below target

    # Store initial TPI parameters for verification
    assert entity.proportional_algorithm.tpi_coef_int == 0.3
    assert entity.proportional_algorithm.tpi_coef_ext == 0.01
    assert entity.minimal_activation_delay == 30
    assert entity.minimal_deactivation_delay == 30
    assert entity.proportional_algorithm.tpi_threshold_low == 0.0
    assert entity.proportional_algorithm.tpi_threshold_high == 0.0

    # Call the service to change TPI parameters
    new_tpi_coef_int = 0.6
    new_tpi_coef_ext = 0.02
    new_minimal_activation_delay = 60
    new_minimal_deactivation_delay = 60
    new_tpi_threshold_low = -0.5
    new_tpi_threshold_high = 0.5

    await entity.service_set_tpi_parameters(
        tpi_coef_int=new_tpi_coef_int,
        tpi_coef_ext=new_tpi_coef_ext,
        minimal_activation_delay=new_minimal_activation_delay,
        minimal_deactivation_delay=new_minimal_deactivation_delay,
        tpi_threshold_low=new_tpi_threshold_low,
        tpi_threshold_high=new_tpi_threshold_high,
    )
    await hass.async_block_till_done()

    # The service does not reload the thermostat: the same entity keeps running
    assert search_entity(hass, "climate.theoverswitchmockname", CLIMATE_DOMAIN) is entity

    await send_temperature_change_event(entity, 17, now)
    await send_ext_temperature_change_event(entity, 17, now)
    await hass.async_block_till_done()

    # Verify that TPI parameters have been updated
    assert entity.proportional_algorithm.tpi_coef_int == new_tpi_coef_int
    assert entity.proportional_algorithm.tpi_coef_ext == new_tpi_coef_ext
    assert entity.minimal_activation_delay == new_minimal_activation_delay
    assert entity.minimal_deactivation_delay == new_minimal_deactivation_delay
    assert entity.proportional_algorithm.tpi_threshold_low == new_tpi_threshold_low
    assert entity.proportional_algorithm.tpi_threshold_high == new_tpi_threshold_high

    # Get the new on_percent after parameter change
    new_on_percent = entity.proportional_algorithm.on_percent
    assert new_on_percent is not None

    # Verify that on_percent has changed
    # With higher coefficients, the on_percent should be higher (more aggressive heating)
    assert new_on_percent != initial_on_percent, f"on_percent should have changed after TPI parameter update. " f"Initial: {initial_on_percent}, New: {new_on_percent}"
    assert new_on_percent > initial_on_percent, f"on_percent should be higher with increased TPI coefficients. " f"Initial: {initial_on_percent}, New: {new_on_percent}"

    initial_on_percent = new_on_percent

    # Test partial parameter update (only some parameters)
    await entity.service_set_tpi_parameters(
        tpi_coef_int=0.4,
        tpi_coef_ext=None,  # Should keep previous value
    )
    await hass.async_block_till_done()

    # The service does not reload the thermostat: the same entity keeps running
    assert search_entity(hass, "climate.theoverswitchmockname", CLIMATE_DOMAIN) is entity

    await send_temperature_change_event(entity, 17, now)
    await send_ext_temperature_change_event(entity, 17, now)
    await hass.async_block_till_done()

    assert entity.proportional_algorithm.tpi_coef_int == 0.4
    assert entity.proportional_algorithm.tpi_coef_ext == new_tpi_coef_ext  # Should remain unchanged

    # Get the new on_percent after parameter change
    new_on_percent = entity.proportional_algorithm.on_percent
    assert new_on_percent is not None

    assert new_on_percent != initial_on_percent, f"on_percent should have changed after TPI parameter update. " f"Initial: {initial_on_percent}, New: {new_on_percent}"

    entity.remove_thermostat()


async def test_service_set_tpi_parameters_keeps_the_running_thermostat(
    hass: HomeAssistant, skip_hass_states_is_state, skip_turn_on_off_heater, fake_underlying_switch: MockSwitch
):
    """The service saves the TPI parameters without reloading the thermostat; the new values apply from the next cycle."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TpiNoReload",
        unique_id="tpiNoReload",
        data={
            CONF_NAME: "TpiNoReload",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            "comfort_temp": 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 30,
        },
    )
    entity: BaseThermostat = await create_thermostat(hass, entry, "climate.tpinoreload")
    now: datetime = datetime.now(tz=get_tz(hass))
    await send_temperature_change_event(entity, 17, now)
    await send_ext_temperature_change_event(entity, 5, now)
    await entity.async_set_hvac_mode(HVACMode.HEAT)
    await entity.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    initial_on_percent = entity.proportional_algorithm.on_percent

    with patch.object(entity.cycle_scheduler, "start_cycle", new_callable=AsyncMock) as start_cycle:
        await entity.service_set_tpi_parameters(tpi_coef_int=0.6, tpi_coef_ext=0.02)
        await hass.async_block_till_done()

    # The same thermostat keeps running: it was not reloaded
    assert search_entity(hass, "climate.tpinoreload", CLIMATE_DOMAIN) is entity
    assert not entity.is_removed
    # The parameters are saved and used by the regulation
    assert entry.data[CONF_TPI_COEF_INT] == 0.6
    assert entry.data[CONF_TPI_COEF_EXT] == 0.02
    assert entity.proportional_algorithm.tpi_coef_int == 0.6
    assert entity.proportional_algorithm.on_percent > initial_on_percent
    # The running cycle is not restarted: the new power applies from the next cycle
    assert not any(call.args[2:3] == (True,) or call.kwargs.get("force") for call in start_cycle.await_args_list)

    entity.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_tpi_services_not_allowed_on_over_climate(hass: HomeAssistant, skip_hass_states_is_state, skip_turn_on_off_heater):
    """The TPI parameter and auto-TPI services are refused on an over_climate VTherm"""

    set_entity_states(
        hass, entity_id="climate.mock_climate", state=HVACMode.HEAT, attributes={"supported_features": ClimateEntityFeature.TARGET_TEMPERATURE}
    )

    entity: BaseThermostat = await create_thermostat(
        hass, climate_entry(unique_id="tpiOverClimate"), "climate.theoverclimatemockname"
    )
    assert entity.is_over_climate is True
    assert getattr(entity, "proportional_algorithm", None) is None

    with pytest.raises(ServiceValidationError, match="set_tpi_parameters service is only available"):
        await entity.service_set_tpi_parameters(
            tpi_coef_int=0.6,
            tpi_coef_ext=0.02,
            minimal_activation_delay=60,
            minimal_deactivation_delay=60,
            tpi_threshold_low=-0.5,
            tpi_threshold_high=0.5,
        )

    with pytest.raises(ServiceValidationError, match="set_auto_tpi_mode service is only available"):
        await entity.service_set_auto_tpi_mode(
            auto_tpi_mode=True,
            reinitialise=True,
        )

    entity.remove_thermostat()
    await hass.async_block_till_done()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_service_set_tpi_parameters_refusal_paths(
    hass: HomeAssistant, skip_hass_states_is_state, skip_turn_on_off_heater, fake_underlying_switch: MockSwitch, init_central_config
):
    """service_set_tpi_parameters refuses locked, central-config, missing-algorithm and missing-entry calls without writing config."""
    # 1. Locked thermostat: silent no-op without modifying parameters or config entry
    locked_entry = MockConfigEntry(
        domain=DOMAIN,
        title="TpiLocked",
        unique_id="tpiLocked",
        data={
            CONF_NAME: "TpiLocked",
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
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_LOCK_USERS: True,
            CONF_LOCK_AUTOMATIONS: True,
        },
    )
    locked_entity: BaseThermostat = await create_thermostat(hass, locked_entry, "climate.tpilocked")
    await locked_entity.service_lock()
    assert locked_entity.lock_manager.is_locked is True

    with patch(
        "custom_components.versatile_thermostat.prop_handler_tpi.async_update_entry_without_reload"
    ) as mock_update:
        result = await locked_entity.service_set_tpi_parameters(tpi_coef_int=0.9, tpi_coef_ext=0.05)

    assert result is None
    assert locked_entity.proportional_algorithm.tpi_coef_int == 0.3
    assert locked_entity.proportional_algorithm.tpi_coef_ext == 0.01
    assert locked_entry.data[CONF_TPI_COEF_INT] == 0.3
    mock_update.assert_not_called()
    locked_entity.remove_thermostat()

    # 2. Central TPI configuration: raises ServiceValidationError without writing config
    central_tpi_entry = MockConfigEntry(
        domain=DOMAIN,
        title="TpiCentral",
        unique_id="tpiCentral",
        data={
            CONF_NAME: "TpiCentral",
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
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_USE_TPI_CENTRAL_CONFIG: True,
        },
    )
    central_entity: BaseThermostat = await create_thermostat(hass, central_tpi_entry, "climate.tpicentral")
    initial_int = central_entity.proportional_algorithm.tpi_coef_int
    with patch(
        "custom_components.versatile_thermostat.prop_handler_tpi.async_update_entry_without_reload"
    ) as mock_update, pytest.raises(ServiceValidationError, match="central TPI configuration"):
        await central_entity.service_set_tpi_parameters(tpi_coef_int=0.8)

    assert central_entity.proportional_algorithm.tpi_coef_int == initial_int
    assert CONF_TPI_COEF_INT not in central_tpi_entry.data
    mock_update.assert_not_called()
    central_entity.remove_thermostat()

    # 3. Missing algorithm and missing config entry: both raise ServiceValidationError without writing config
    local_entry = MockConfigEntry(
        domain=DOMAIN,
        title="TpiLocal",
        unique_id="tpiLocal",
        data={
            CONF_NAME: "TpiLocal",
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
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
        },
    )
    local_entity: BaseThermostat = await create_thermostat(hass, local_entry, "climate.tpilocal")
    saved_algo = local_entity.prop_algorithm
    local_entity.prop_algorithm = None
    with patch(
        "custom_components.versatile_thermostat.prop_handler_tpi.async_update_entry_without_reload"
    ) as mock_update, pytest.raises(ServiceValidationError, match="No TPI algorithm"):
        await local_entity.service_set_tpi_parameters(tpi_coef_int=0.8)
    assert local_entry.data[CONF_TPI_COEF_INT] == 0.3
    mock_update.assert_not_called()

    local_entity.prop_algorithm = saved_algo
    await hass.config_entries.async_remove(local_entry.entry_id)
    with patch(
        "custom_components.versatile_thermostat.prop_handler_tpi.async_update_entry_without_reload"
    ) as mock_update, pytest.raises(ServiceValidationError, match="No config entry"):
        await local_entity.service_set_tpi_parameters(tpi_coef_int=0.8)
    assert local_entity.proportional_algorithm.tpi_coef_int == 0.3
    mock_update.assert_not_called()

    await hass.async_block_till_done()
