# pylint: disable=line-too-long, disable=protected-access

""" Test the normal start of a Switch AC Thermostat """
from unittest.mock import MagicMock, PropertyMock, patch, call
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant, State
from homeassistant.components.climate import HVACAction, HVACMode
from homeassistant.components.number import SERVICE_SET_VALUE

from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed, mock_restore_cache
from vtherm_api.command_receipt import AppliedCommandReceipt, CommandAlteration, CommandReceiptKind

from custom_components.versatile_thermostat.thermostat_valve import ThermostatOverValve

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .test_inhibition import VALVE, spy_services, valve_entry


def _restore_valve_heat(hass: HomeAssistant) -> str:
    """Restore the thermostat in HEAT before the number entities initialize."""
    entity_id = "climate.theovervalvemockname"
    restored = {"hvac_mode": "heat", "target_temperature": 20, "preset": "none"}
    mock_restore_cache(hass, [State(entity_id, HVACMode.HEAT, {ATTR_CURRENT_STATE: restored, ATTR_REQUESTED_STATE: restored})])
    return entity_id


@pytest.mark.parametrize(
    ("opening", "temperature", "expected_writes"),
    [
        pytest.param(100, 18, [], id="unchanged"),
        pytest.param(50, 19, [48], id="map-demand-once"),
        pytest.param(2, 21, [0], id="first-demand-zero"),
    ],
)
async def test_over_valve_restored_heat(hass: HomeAssistant, fake_underlying_valve: MockNumber, opening: int, temperature: int, expected_writes: list[int]) -> None:
    """Preserve the measured opening until the first room temperature establishes demand."""
    entry = valve_entry(**{CONF_TPI_COEF_INT: 0.5, CONF_TPI_COEF_EXT: 0, CONF_OPENING_THRESHOLD_DEGREE: 3})
    entity_id = _restore_valve_heat(hass)
    fake_underlying_valve.set_native_value(opening)
    await hass.async_block_till_done()

    with spy_services([VALVE]) as spy:
        entity = await create_thermostat(hass, entry, entity_id)
        await hass.async_block_till_done()
        assert entity.is_ready
        assert entity.vtherm_hvac_mode == VThermHvacMode_HEAT
        assert entity.on_percent is None
        assert spy.calls == []

        # A one-degree shortfall gives 50% demand, mapped to 48% by the 3% threshold.
        hass.states.async_set(entry.data[CONF_TEMP_SENSOR], str(temperature))
        await hass.async_block_till_done()
        assert entity.on_percent is not None
        assert spy.calls == [(NUMBER_DOMAIN, SERVICE_SET_VALUE, VALVE, {"value": value}) for value in expected_writes]

        spy.reset()
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        replacement = search_entity(hass, entity_id, CLIMATE_DOMAIN)
        assert replacement is not entity
        assert replacement.is_ready
        assert replacement.vtherm_hvac_mode == VThermHvacMode_HEAT
        assert replacement.current_temperature == temperature
        assert spy.calls == []
        replacement.remove_thermostat()


@pytest.mark.parametrize(("opening", "threshold", "expected_writes"), [(60, 0, []), (35, 0, [60]), (35, 20, [50])])
async def test_valve_reports_after_demand(hass: HomeAssistant, opening: int, threshold: int, expected_writes: list[int]) -> None:
    """A late valve report must allow the first cycle to apply the known demand once."""
    entry = valve_entry(**{CONF_TPI_COEF_EXT: 0, CONF_OPENING_THRESHOLD_DEGREE: threshold})
    entity = await create_thermostat(hass, entry, _restore_valve_heat(hass))
    hass.states.async_set(entry.data[CONF_TEMP_SENSOR], "18")
    await hass.async_block_till_done()
    assert not entity.is_ready
    assert entity.valve_demand_percent == 60

    with spy_services([VALVE]) as spy:
        await create_and_register_mock_number(hass, "mock_valve", "Valve", value=opening)
        assert entity.is_ready
        assert spy.calls == [(NUMBER_DOMAIN, SERVICE_SET_VALUE, VALVE, {"value": value}) for value in expected_writes]
        entity.remove_thermostat()


async def test_off_closes_valves_while_waiting_for_demand(hass: HomeAssistant, fake_underlying_valve: MockNumber) -> None:
    """Track each opening separately and honor OFF even without a room temperature."""
    valves = [VALVE, "number.second_valve"]
    entry = valve_entry(**{CONF_UNDERLYING_LIST: valves, CONF_MAX_CLOSING_DEGREE: 60})
    entity_id = _restore_valve_heat(hass)
    fake_underlying_valve.set_native_value(80)
    await hass.async_block_till_done()

    with spy_services(valves) as spy:
        entity = await create_thermostat(hass, entry, entity_id)
        await hass.async_block_till_done()
        assert not entity.is_ready
        second = await create_and_register_mock_number(hass, "second_valve", "Second valve", value=70)
        assert entity.is_ready
        assert entity.extra_state_attributes["valve_command_by_valve"] == [80, 70]
        assert spy.calls == []

        await entity.async_set_hvac_mode(VThermHvacMode_OFF)
        await hass.async_block_till_done()
        assert fake_underlying_valve.native_value == second.native_value == 40
        entity.remove_thermostat()


async def test_initial_zero_does_not_delay_heating(hass: HomeAssistant, fake_underlying_valve: MockNumber) -> None:
    """A first zero establishes demand without starting the regulation period."""
    entry = valve_entry(**{CONF_AUTO_REGULATION_PERIOD_MIN: 30})
    entity = await create_thermostat(hass, entry, "climate.theovervalvemockname")
    await entity.async_set_temperature(temperature=20)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    assert entity.valve_demand_percent is None

    hass.states.async_set(entry.data[CONF_TEMP_SENSOR], "21")
    await hass.async_block_till_done()
    assert entity.valve_demand_percent == 0

    hass.states.async_set(entry.data[CONF_TEMP_SENSOR], "16")
    await hass.async_block_till_done()
    assert fake_underlying_valve.native_value == 100
    entity.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_over_valve_full_start(hass: HomeAssistant, skip_hass_states_is_state, fake_underlying_valve: MockNumber):  # pylint: disable=unused-argument
    """Test the normal full start of a thermostat in thermostat_over_valve type"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverValveMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverValveMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            VThermPreset.FROST + PRESET_TEMP_SUFFIX: 7,
            VThermPreset.ECO + PRESET_TEMP_SUFFIX: 17,
            VThermPreset.COMFORT + PRESET_TEMP_SUFFIX: 19,
            VThermPreset.BOOST + PRESET_TEMP_SUFFIX: 21,
            CONF_USE_WINDOW_FEATURE: True,
            CONF_USE_MOTION_FEATURE: True,
            CONF_USE_POWER_FEATURE: True,
            CONF_USE_PRESENCE_FEATURE: True,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MOTION_SENSOR: "input_boolean.motion_sensor",
            CONF_WINDOW_SENSOR: "binary_sensor.window_sensor",
            CONF_WINDOW_DELAY: 10,
            CONF_MOTION_DELAY: 10,
            CONF_MOTION_OFF_DELAY: 30,
            CONF_MOTION_PRESET: VThermPreset.COMFORT,
            CONF_NO_MOTION_PRESET: VThermPreset.ECO,
            CONF_PRESENCE_SENSOR: "person.presence_sensor",
            VThermPreset.FROST + PRESET_AWAY_SUFFIX + PRESET_TEMP_SUFFIX: 7,
            VThermPreset.ECO + PRESET_AWAY_SUFFIX + PRESET_TEMP_SUFFIX: 17.1,
            VThermPreset.COMFORT + PRESET_AWAY_SUFFIX + PRESET_TEMP_SUFFIX: 17.2,
            VThermPreset.BOOST + PRESET_AWAY_SUFFIX + PRESET_TEMP_SUFFIX: 17.3,
            CONF_PRESET_POWER: 10,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_DEVICE_POWER: 100,
            CONF_AC_MODE: False,
        },
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # 1. create the entity
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event:

        entity = await create_thermostat(hass, entry, "climate.theovervalvemockname")

        assert entity
        assert isinstance(entity, ThermostatOverValve)

        assert entity.name == "TheOverValveMockName"
        assert entity.is_over_climate is False
        assert entity.is_over_switch is False
        assert entity.is_over_valve is True
        assert entity.ac_mode is False
        assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
        assert entity.hvac_action is HVACAction.OFF
        assert entity.vtherm_hvac_modes == [VThermHvacMode_HEAT, VThermHvacMode_SLEEP, VThermHvacMode_OFF]
        assert entity.target_temperature == entity.min_temp
        assert entity.preset_modes == [
            VThermPreset.NONE,
            VThermPreset.FROST,
            VThermPreset.ECO,
            VThermPreset.COMFORT,
            VThermPreset.BOOST,
            VThermPreset.ACTIVITY,
        ]
        assert entity.preset_mode is VThermPreset.NONE
        assert (
            entity.safety_manager.is_safety_detected is False
        )  # pylint: disable=protected-access
        assert entity.window_state is STATE_UNKNOWN
        assert entity.motion_state is STATE_UNKNOWN
        assert entity.presence_state is STATE_UNKNOWN
        assert entity._prop_algorithm is not None  # pylint: disable=protected-access
        assert entity.have_valve_regulation is False

        # should have been called with EventType.PRESET_EVENT and EventType.HVAC_MODE_EVENT
        # assert mock_send_event.call_count == 2
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.NONE}),
                call.send_event(
                    EventType.HVAC_MODE_EVENT,
                    {"hvac_mode": VThermHvacMode_OFF},
                ),
            ]
        )

    # 2. Set the VThermHvacMode to HEAT, with manual preset and target_temp to 18 before receiving temperature
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event:
        # Select a hvacmode, presence and preset
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        #
        assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
        # No heating now
        assert entity.valve_open_percent == 0
        assert entity.hvac_action == HVACAction.IDLE
        assert mock_send_event.call_count == 1
        mock_send_event.assert_has_calls(
            [
                call.send_event(
                    EventType.HVAC_MODE_EVENT,
                    {"hvac_mode": VThermHvacMode_HEAT},
                ),
            ]
        )

        # set manual target temp
        await entity.async_set_temperature(temperature=18)
        assert entity.preset_mode == VThermPreset.NONE  # Manual mode
        assert entity.target_temperature == 18
        # Nothing have changed cause we don't have room and external temperature
        assert mock_send_event.call_count == 1

    # 3. Set temperature and external temperature
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
        # Change temperature
        event_timestamp = now - timedelta(minutes=10)
        await send_temperature_change_event(entity, 15, datetime.now())
        assert entity.valve_open_percent == 90

        await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 90)

        await send_ext_temperature_change_event(entity, 10, datetime.now())
        # Should heating strongly now
        assert entity.valve_open_percent == 98
        await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 98)
        assert entity.is_device_active is True
        assert entity.hvac_action == HVACAction.HEATING

        assert mock_send_event.call_count == 0

        # Change to preset Comfort
        # Change presence to off
        event_timestamp = now - timedelta(minutes=4)
        await send_presence_change_event(entity, False, True, event_timestamp)
        await entity.async_set_preset_mode(preset_mode=VThermPreset.COMFORT)
        assert entity.preset_mode == VThermPreset.COMFORT
        assert entity.target_temperature == 17.2  # Comfort with presence off
        assert entity.valve_open_percent == 73
        assert entity.is_device_active is True
        assert entity.hvac_action == HVACAction.HEATING

        # Change presence to on
        event_timestamp = now - timedelta(minutes=3)
        await send_presence_change_event(entity, True, False, event_timestamp)
        assert entity.presence_state == STATE_ON  # pylint: disable=protected-access
        assert entity.preset_mode == VThermPreset.COMFORT
        assert entity.target_temperature == 19
        assert entity.valve_open_percent == 100  # Full heating
        assert entity.is_device_active is True
        assert entity.hvac_action == HVACAction.HEATING

    # 4. Change internal temperature and min / max of the valve
    fake_underlying_valve.set_min_value(10)
    fake_underlying_valve.set_max_value(50)

    # force reload of min/max
    entity.underlying_entity(0)._min_open = fake_underlying_valve.min_value
    entity.underlying_entity(0)._max_open = fake_underlying_valve.max_value

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
        # Force reload the underlying valve entity. For test only
        event_timestamp = now - timedelta(minutes=2)
        await send_temperature_change_event(entity, 20, datetime.now())
        assert entity.valve_open_percent == 0
        await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 10)
        assert entity.is_device_active is False  # 10 is send but <= min_open
        assert entity.hvac_action == HVACAction.IDLE  # IDLE due to 10 min_open

        # switch to Eco
        await entity.async_set_preset_mode(VThermPreset.ECO)
        assert entity.preset_mode == VThermPreset.ECO
        assert entity.target_temperature == 17
        assert entity.valve_open_percent == 0
        await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 10)

        # Unset the presence (Eco-away - 17.1)
        event_timestamp = now - timedelta(minutes=1)
        await send_presence_change_event(entity, False, True, event_timestamp)
        assert entity.presence_state == STATE_OFF  # pylint: disable=protected-access
        assert entity.valve_open_percent == 0
        assert entity.target_temperature == 17.1  # eco_away
        assert entity.is_device_active is False  # 10 is the min
        assert entity.hvac_action == HVACAction.IDLE
        await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 10)

    # 5. Test window open/close (with a normal min/max so that is_device_active is False when open_percent is 0)
    fake_underlying_valve.set_min_value(0)
    fake_underlying_valve.set_max_value(255)

    # force reload of min/max
    entity.underlying_entity(0)._min_open = fake_underlying_valve.min_value
    entity.underlying_entity(0)._max_open = fake_underlying_valve.max_value

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
        # Open a window
        with patch("homeassistant.helpers.condition.state", return_value=True):
            event_timestamp = now - timedelta(minutes=1)
            try_condition = await send_window_change_event(
                entity, True, False, event_timestamp
            )

            # Confirme the window event
            await try_condition(None)

            assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
            assert entity.hvac_action is HVACAction.OFF
            assert entity.target_temperature == 17.1  # eco away
            assert entity.valve_open_percent == 0
            await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 0)

        # Close a window () -> Eco away
        with patch("homeassistant.helpers.condition.state", return_value=True):
            event_timestamp = now - timedelta(minutes=0)
            try_condition = await send_window_change_event(
                entity, False, True, event_timestamp
            )

            # Confirme the window event
            await try_condition(None)

            assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
            assert entity.hvac_action is HVACAction.IDLE  # heating but valve is at min -> idle
            assert entity.target_temperature == 17.1  # eco away
            assert entity.valve_open_percent == 0
            await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 0)


@pytest.mark.parametrize(
    (
        "ac_mode",
        "max_opening_degrees",
        "expected_hvac_modes",
        "expected_regulation_command",
        "expected_command",
        "current_temperature",
    ),
    [
        (False, "", [VThermHvacMode_HEAT, VThermHvacMode_SLEEP, VThermHvacMode_OFF], 40, 100, 18),
        (False, "70", [VThermHvacMode_HEAT, VThermHvacMode_SLEEP, VThermHvacMode_OFF], 28, 70, 18),
        (True, "", [VThermHvacMode_HEAT, VThermHvacMode_COOL, VThermHvacMode_SLEEP, VThermHvacMode_OFF], 40, 100, 26),
    ],
)
async def test_over_valve_sleep_mode(
    hass: HomeAssistant,
    fake_underlying_valve: MockNumber,
    ac_mode: bool,
    max_opening_degrees: str,
    expected_hvac_modes: list,
    expected_regulation_command: int,
    expected_command: int,
    current_temperature: int,
):
    """Test sleep mode opens an over_valve without counting it as heating."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="OverValveSleep",
        unique_id=f"overValveSleep-{ac_mode}-{max_opening_degrees}",
        data={
            CONF_NAME: "OverValveSleep",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_AUTO_REGULATION_DTEMP: 0,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_MAX_OPENING_DEGREES: max_opening_degrees,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_AC_MODE: ac_mode,
        },
    )
    vtherm: ThermostatOverValve = await create_thermostat(
        hass,
        entry,
        "climate.overvalvesleep",
        temps=default_temperatures_ac if ac_mode else default_temperatures,
    )
    now = datetime.now(tz=get_tz(hass))
    active_mode = VThermHvacMode_COOL if ac_mode else VThermHvacMode_HEAT

    assert vtherm.vtherm_hvac_modes == expected_hvac_modes
    if ac_mode:
        # the VTherm starts in HEAT: the COOL mode is only reachable through an explicit command
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT

    await send_temperature_change_event(vtherm, current_temperature, now)
    await send_ext_temperature_change_event(vtherm, current_temperature, now)
    await vtherm.async_set_hvac_mode(active_mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == expected_regulation_command)

    assert vtherm.target_temperature == (25 if ac_mode else 19)
    assert vtherm.preset_mode == VThermPreset.COMFORT

    await vtherm.service_set_hvac_mode_sleep()
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == expected_command)

    assert vtherm.vtherm_hvac_mode is VThermHvacMode_SLEEP
    assert vtherm.hvac_mode.value == "off"
    assert vtherm.is_sleeping is True
    assert vtherm.hvac_off_reason == HVAC_OFF_REASON_SLEEP_MODE
    assert vtherm.hvac_action is HVACAction.OFF
    assert vtherm.valve_open_percent == 100
    assert vtherm.device_actives == []
    assert vtherm.nb_device_actives == 0
    # SLEEP is an OFF-like mode, so the preset temperature is not the cool one anymore
    assert vtherm.target_temperature == 19
    assert vtherm.preset_mode == VThermPreset.COMFORT

    # the resume goes back to the mode the VTherm was in before sleeping
    await vtherm.async_set_hvac_mode(active_mode)
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == expected_regulation_command)

    assert vtherm.is_sleeping is False
    assert vtherm.hvac_off_reason is None
    assert vtherm.vtherm_hvac_mode is active_mode
    assert vtherm.target_temperature == (25 if ac_mode else 19)
    assert vtherm.valve_open_percent == 40
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_over_valve_regulation(hass: HomeAssistant, skip_hass_states_is_state, fake_underlying_valve: MockNumber):  # pylint: disable=unused-argument
    """Test the normal full start of a thermostat in thermostat_over_switch type"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverValveMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverValveMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            VThermPreset.FROST + PRESET_TEMP_SUFFIX: 7,
            VThermPreset.ECO + PRESET_TEMP_SUFFIX: 17,
            VThermPreset.COMFORT + PRESET_TEMP_SUFFIX: 19,
            VThermPreset.BOOST + PRESET_TEMP_SUFFIX: 21,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 60,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            # only send new valve open percent if dtemp is > 5%
            CONF_AUTO_REGULATION_DTEMP: 5,
            # only send new valve open percent last mesure was more than 5 min ago
            CONF_AUTO_REGULATION_PERIOD_MIN: 5,
        },
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # 1. prepare the Valve at now
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event:
        entity: ThermostatOverValve = await create_thermostat(
            hass, entry, "climate.theovervalvemockname"
        )
        assert entity
        assert isinstance(entity, ThermostatOverValve)

        assert entity.name == "TheOverValveMockName"
        assert entity.is_over_valve is True
        assert entity._auto_regulation_dpercent == 5
        assert entity._auto_regulation_period_min == 5
        assert entity.target_temperature == entity.min_temp
        assert entity._prop_algorithm is not None

    # 2. Set the VThermHvacMode to HEAT, with manual preset and target_temp to 18 before receiving temperature
    # at now +1
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event:
        now = now + timedelta(minutes=1)
        entity._set_now(now)

        # Select a hvacmode, presence and preset
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
        # No heating now
        assert entity.valve_open_percent == 0
        assert entity.hvac_action == HVACAction.IDLE
        assert mock_send_event.call_count == 1
        mock_send_event.assert_has_calls(
            [
                call.send_event(
                    EventType.HVAC_MODE_EVENT,
                    {"hvac_mode": VThermHvacMode_HEAT},
                ),
            ]
        )

    # 3. Set the preset
    # at now +1
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event:
        now = now + timedelta(minutes=1)
        entity._set_now(now)

        # set preset
        await entity.async_set_preset_mode(VThermPreset.BOOST)
        assert entity.preset_mode == VThermPreset.BOOST
        assert entity.target_temperature == 21
        # the preset have changed
        assert mock_send_event.call_count == 1
        mock_send_event.assert_has_calls(
            [
                call.send_event(
                    EventType.PRESET_EVENT,
                    {"preset": VThermPreset.BOOST},
                ),
            ]
        )

        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
        # Still no heating because we don't have temperature
        assert entity.valve_open_percent == 0
        assert entity.hvac_action == HVACAction.IDLE

    # 4. Set temperature and external temperature
    # at now + 1 (but the _last_calculation_timestamp is still not send)
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event, patch(
        "homeassistant.core.ServiceRegistry.async_call"
    ) as mock_service_call, patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(entity_id="number.mock_valve", state="50"),
    ):
        # Change temperature
        now = now + timedelta(minutes=1)
        entity._set_now(now)

        await send_temperature_change_event(entity, 18, now)
        assert entity.valve_open_percent == 90

        # Simulate the next cycle
        await entity.async_control_heating(force=True)
        # cannot work because the service_call is mocked
        # assert entity.is_device_active is True
        # assert entity.hvac_action == HVACAction.HEATING

        assert mock_service_call.call_count == 1
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "number",
                    SERVICE_SET_VALUE,
                    {"value": 90},
                    False,
                    None,
                    {"entity_id": "number.mock_valve"},
                    False,
                ),
            ]
        )

        assert mock_send_event.call_count == 0

    # 5. Set external temperature
    # at now + 1
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "homeassistant.core.ServiceRegistry.async_call"
    ) as mock_service_call, patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(entity_id="number.mock_valve", state="90"),
    ):
        # Change external temperature
        now = now + timedelta(minutes=1)
        entity._set_now(now)

        await send_ext_temperature_change_event(entity, 10, now)

        # Should not have change due to regulation (period_min !)
        assert entity.valve_open_percent == 90
        # cannot work because the service_call is mocked
        # assert entity.is_device_active is True
        # assert entity.hvac_action == HVACAction.HEATING

        assert mock_service_call.call_count == 0
        assert mock_send_event.call_count == 0

    # 6. Set temperature
    # at now + 5 (to avoid the period_min threshold)
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "homeassistant.core.ServiceRegistry.async_call"
    ) as mock_service_call, patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(entity_id="number.mock_valve", state="90"),
    ):
        # Change external temperature
        now = now + timedelta(minutes=5)
        entity._set_now(now)

        await send_ext_temperature_change_event(entity, 15, now)

        # Should have change this time to 96
        assert entity.valve_open_percent == 96
        # cannot work because the service_call is mocked
        # assert entity.is_device_active is True
        # assert entity.hvac_action == HVACAction.HEATING

        assert mock_service_call.call_count == 1
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "number",
                    SERVICE_SET_VALUE,
                    {"value": 96},
                    False,
                    None,
                    {"entity_id": "number.mock_valve"},
                    False,
                ),
            ]
        )
        assert mock_send_event.call_count == 0

    # 7. Set small temperature update to test dtemp threshold
    # at now + 5
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "homeassistant.core.ServiceRegistry.async_call"
    ) as mock_service_call, patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(entity_id="number.mock_valve", state="96"),
    ):
        # Change external temperature
        now = now + timedelta(minutes=5)
        entity._set_now(now)

        # this generate a delta percent of -3
        await send_temperature_change_event(entity, 18.1, now)

        # Should not have due to dtemp
        assert entity.valve_open_percent == 96
        # cannot work because the service_call is mocked
        # assert entity.is_device_active is True
        # assert entity.hvac_action == HVACAction.HEATING

        assert mock_service_call.call_count == 0
        assert mock_send_event.call_count == 0


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_bug_533(hass: HomeAssistant, skip_hass_states_is_state, fake_underlying_valve: MockNumber):  # pylint: disable=unused-argument
    """Test that with an over_valve and _auto_regulation_dpercent is set that the valve could close totally"""

    # vtherm_api: VersatileThermostatAPI = VersatileThermostatAPI.get_vtherm_api(hass)

    # The temperatures to set
    temps = {
        "frost": 7.0,
        "eco": 17.0,
        "comfort": 19.0,
        "boost": 21.0,
    }

    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverValveMockName",
        unique_id="overValveUniqueId",
        data={
            CONF_NAME: "overValve",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.5,
            CONF_TPI_COEF_EXT: 0,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_AUTO_REGULATION_DTEMP: 10,  # This parameter makes the bug
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 60,
        },
        # | temps,
    )

    # Not used because number is not registred so we can use directly the underlying number
    # fake_underlying_number = MockNumber(
    #     hass=hass, unique_id="mock_number", name="mock_number"
    # )

    vtherm: ThermostatOverValve = await create_thermostat(
        hass, config_entry, "climate.overvalve"
    )

    assert vtherm is not None

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # Set all temps and check they are correctly initialized
    await set_all_climate_preset_temp(hass, vtherm, temps, "overvalve")
    await send_temperature_change_event(vtherm, 15, now)
    await send_ext_temperature_change_event(vtherm, 15, now)

    # 1. Set mode to Heat and preset to Comfort
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    with patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(
            entity_id="number.mock_valve",
            state="99",
            attributes={"min": 0, "max": 100},
        ),
    ), patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()

        assert vtherm.target_temperature == 19.0
        assert mock_service_call.call_count == 1
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "number",
                    SERVICE_SET_VALUE,
                    {"value": 100},
                    False,
                    None,
                    {"entity_id": "number.mock_valve"},
                    False
                ),
            ]
        )

    # 2. set current temperature to 18 -> still 50% open, so there is a call
    now = now + timedelta(minutes=1)
    with patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(
            entity_id="number.mock_valve",
            state="100",
            attributes={"min": 0, "max": 100},
        ),
    ), patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await send_temperature_change_event(vtherm, 18, now)
        await hass.async_block_till_done()

        assert mock_service_call.call_count == 1
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "number",
                    SERVICE_SET_VALUE,
                    {"value": 50},
                    False,
                    None,
                    {"entity_id": "number.mock_valve"},
                    False
                ),
            ]
        )

    # 3. set current temperature to 18.8 -> still 10% open, so there is one call
    now = now + timedelta(minutes=1)
    with patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(
            entity_id="number.mock_valve",
            state="50",
            attributes={"min": 0, "max": 100},
        ),
    ), patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await send_temperature_change_event(vtherm, 18.8, now)
        await hass.async_block_till_done()

        assert mock_service_call.call_count == 1
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "number",
                    SERVICE_SET_VALUE,
                    {"value": 10},
                    False,
                    None,
                    {"entity_id": "number.mock_valve"},
                    False
                ),
            ]
        )

    # 4. set current temperature to 19 -> should have 0% open and one call to set the 0
    now = now + timedelta(minutes=1)
    with patch(
        "homeassistant.core.StateMachine.get",
        return_value=State(
            entity_id="number.mock_valve",
            state="10",  # the previous value
            attributes={"min": 0, "max": 100},
        ),
    ), patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await send_temperature_change_event(vtherm, 19, now)
        await hass.async_block_till_done()

        assert mock_service_call.call_count == 1
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "number",
                    SERVICE_SET_VALUE,
                    {"value": 0},
                    False,
                    None,
                    {"entity_id": "number.mock_valve"},
                    False
                ),
            ]
        )


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_over_valve_command_receipts(hass: HomeAssistant, skip_hass_states_is_state, fake_underlying_valve: MockNumber):  # pylint: disable=unused-argument
    """Applied-command receipts of an over_valve: retained update and deferred update without request_id"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverValveMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverValveMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            VThermPreset.FROST + PRESET_TEMP_SUFFIX: 7,
            VThermPreset.ECO + PRESET_TEMP_SUFFIX: 17,
            VThermPreset.COMFORT + PRESET_TEMP_SUFFIX: 19,
            VThermPreset.BOOST + PRESET_TEMP_SUFFIX: 21,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 60,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_AUTO_REGULATION_DTEMP: 5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 5,
        },
    )

    now: datetime = datetime.now(tz=get_tz(hass))

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"):
        entity: ThermostatOverValve = await create_thermostat(hass, entry, "climate.theovervalvemockname")
        assert isinstance(entity, ThermostatOverValve)
        entity._set_now(now)
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)

    scheduler = entity.cycle_scheduler
    assert scheduler.is_valve_mode is True
    receipts: list[AppliedCommandReceipt] = []

    async def on_receipt(receipt: AppliedCommandReceipt):
        receipts.append(receipt)

    scheduler.register_command_receipt_callback(on_receipt)

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"), patch(
        "custom_components.versatile_thermostat.thermostat_valve.async_call_later", return_value=MagicMock()
    ) as mock_call_later:
        # 1. a master cycle start applies the request
        now = now + timedelta(minutes=1)
        entity._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.40, force=True, request_id=1)

        assert entity.valve_open_percent == 40
        assert receipts[-1].kind == CommandReceiptKind.CYCLE_START
        assert receipts[-1].request_id == 1
        assert receipts[-1].applied_on_percent == pytest.approx(0.40)
        assert receipts[-1].alterations == frozenset()

        # 2. a running-cycle update within the regulation period is retained and deferred
        now = now + timedelta(minutes=1)
        entity._set_now(now)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.60, force=False, request_id=2)

        assert entity.valve_open_percent == 40
        assert receipts[-1].kind == CommandReceiptKind.UPDATE
        assert receipts[-1].request_id == 2
        assert receipts[-1].requested_on_percent == pytest.approx(0.60)
        assert receipts[-1].applied_on_percent == pytest.approx(0.40)
        assert receipts[-1].alterations == frozenset({CommandAlteration.VALVE_RETAINED})
        deferred_update = mock_call_later.call_args.kwargs["action"]

        # 3. the deferred update is applied by VTherm itself, without request_id
        now = now + timedelta(minutes=5)
        entity._set_now(now)
        with patch.object(ThermostatOverValve, "recalculate"), patch.object(ThermostatOverValve, "safe_on_percent", new_callable=PropertyMock, return_value=0.6):
            await deferred_update(None)

        assert entity.valve_open_percent == 60
        receipt = receipts[-1]
        assert receipt.kind == CommandReceiptKind.UPDATE
        assert receipt.request_id is None
        assert receipt.requested_on_percent == pytest.approx(0.60)
        assert receipt.applied_on_percent == pytest.approx(0.60)
        assert receipt.alterations == frozenset()
        assert receipt.cycle_start_monotonic == receipts[0].cycle_start_monotonic

    entity.remove_thermostat()
    await hass.async_block_till_done()


async def test_over_valve_hvac_mode_change_forces_recalculation(hass: HomeAssistant, fake_underlying_valve: MockNumber):
    """An hvac_mode change must update the valve at once, even inside the regulation period."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="OverValveModeChange",
        unique_id="overValveModeChange",
        data={
            CONF_NAME: "OverValveModeChange",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_AUTO_REGULATION_DTEMP: 5,
            # A long regulation period: without a forced recalculation the new mode would be throttled
            CONF_AUTO_REGULATION_PERIOD_MIN: 30,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_AC_MODE: False,
        },
    )
    vtherm: ThermostatOverValve = await create_thermostat(hass, entry, "climate.overvalvemodechange", temps=default_temperatures)
    now = datetime.now(tz=get_tz(hass))

    await send_temperature_change_event(vtherm, 18, now)
    await send_ext_temperature_change_event(vtherm, 18, now)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 40)
    assert vtherm.valve_open_percent == 40

    # Switching off closes the valve immediately. The Home Assistant HVACMode is used
    # on purpose: it is what the climate service hands over to the thermostat.
    await vtherm.async_set_hvac_mode(HVACMode.OFF)
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 0)
    assert vtherm.valve_open_percent == 0

    # The deferred recalculation scheduled while off must not reopen the valve
    async_fire_time_changed(hass, datetime.now(tz=get_tz(hass)) + timedelta(seconds=25))
    await hass.async_block_till_done()
    assert fake_underlying_valve.native_value == 0
    assert vtherm.valve_open_percent == 0

    # A recalculation after the regulation period stores the 0% demand computed while off
    vtherm._set_now(now + timedelta(minutes=31))  # pylint: disable=protected-access
    vtherm.recalculate()
    assert vtherm.valve_open_percent == 0

    # Switching back on reopens the valve at once, without waiting for the regulation period
    await vtherm.async_set_hvac_mode(HVACMode.HEAT)
    await hass.async_block_till_done()
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 40)
    assert vtherm.valve_open_percent == 40
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_over_valve_incremente_energy(
    hass: HomeAssistant, fake_underlying_valve: MockNumber
):
    """Test incremente_energy on an over_valve thermostat across off, first, subsequent and sleep states."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="OverValveEnergy",
        unique_id="overValveEnergy",
        data={
            CONF_NAME: "OverValveEnergy",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.5,
            CONF_TPI_COEF_EXT: 0.0,
            CONF_AUTO_REGULATION_DTEMP: 0,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_DEVICE_POWER: 120,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_AC_MODE: False,
        },
    )
    vtherm: ThermostatOverValve = await create_thermostat(
        hass, entry, "climate.overvalveenergy", temps=default_temperatures
    )
    now = datetime.now(tz=get_tz(hass))
    energy_sensor = search_entity(hass, "sensor.overvalveenergy_energy", "sensor")
    assert energy_sensor is not None

    # 1. Off mode: incremente_energy does nothing and does not publish state
    assert vtherm.vtherm_hvac_mode is VThermHvacMode_OFF
    vtherm._total_energy = None  # pylint: disable=protected-access
    with patch.object(vtherm, "async_write_ha_state", wraps=vtherm.async_write_ha_state) as write_state:
        vtherm.incremente_energy()
        write_state.assert_not_called()
    assert vtherm.total_energy is None

    # 2. Heat mode with 50% demand -> mean_cycle_power = 60 W -> 5.0 Wh per 5-minute cycle
    await send_temperature_change_event(vtherm, 18, now)
    await send_ext_temperature_change_event(vtherm, 18, now)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)  # target 19 -> delta 1 -> on_percent 0.5
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 50)
    assert vtherm.power_manager.mean_cycle_power == pytest.approx(60.0)

    # First increment from None initializes _total_energy and publishes state
    vtherm._total_energy = None  # pylint: disable=protected-access
    with patch.object(vtherm, "async_write_ha_state", wraps=vtherm.async_write_ha_state) as write_state:
        vtherm.incremente_energy()
        write_state.assert_called_once()
    assert vtherm.total_energy == pytest.approx(5.0)
    state = hass.states.get(vtherm.entity_id)
    assert state is not None
    assert state.attributes["specific_states"]["total_energy"] == pytest.approx(5.0)
    await energy_sensor.async_my_climate_changed()
    assert energy_sensor.state == pytest.approx(5.0)

    # Subsequent increment accumulates energy and publishes updated state
    with patch.object(vtherm, "async_write_ha_state", wraps=vtherm.async_write_ha_state) as write_state:
        vtherm.incremente_energy()
        write_state.assert_called_once()
    assert vtherm.total_energy == pytest.approx(10.0)
    state = hass.states.get(vtherm.entity_id)
    assert state is not None
    assert state.attributes["specific_states"]["total_energy"] == pytest.approx(10.0)
    await energy_sensor.async_my_climate_changed()
    assert energy_sensor.state == pytest.approx(10.0)

    # 3. Sleeping mode: incremente_energy is ignored and energy stays unchanged
    await vtherm.service_set_hvac_mode_sleep()
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 100)
    assert vtherm.is_sleeping is True
    with patch.object(vtherm, "async_write_ha_state", wraps=vtherm.async_write_ha_state) as write_state:
        vtherm.incremente_energy()
        write_state.assert_not_called()
    assert vtherm.total_energy == pytest.approx(10.0)
    await energy_sensor.async_my_climate_changed()
    assert energy_sensor.state == pytest.approx(10.0)

    vtherm.remove_thermostat()

@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_over_valve_safety_power_and_energy(hass: HomeAssistant, skip_hass_states_is_state, fake_underlying_valve: MockNumber):  # pylint: disable=unused-argument
    """In safety mode, the power percent, mean cycle power and energy follow the
    safety default on_percent actually applied to the valve, not the calculated one."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="OverValveSafetyEnergy",
        unique_id="overValveSafetyEnergy",
        data={
            CONF_NAME: "OverValveSafetyEnergy",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_VALVE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_UNDERLYING_LIST: ["number.mock_valve"],
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.5,
            CONF_TPI_COEF_EXT: 0.0,
            CONF_AUTO_REGULATION_DTEMP: 0,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_DEVICE_POWER: 120,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_AC_MODE: False,
        },
    )
    vtherm: ThermostatOverValve = await create_thermostat(hass, entry, "climate.overvalvesafetyenergy", temps=default_temperatures)
    power_percent_sensor = search_entity(hass, "sensor.overvalvesafetyenergy_power_percent", "sensor")
    assert power_percent_sensor is not None
    now = datetime.now(tz=get_tz(hass))

    await send_ext_temperature_change_event(vtherm, 10, now)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)  # target 19

    # An outdated room temperature with a high demand starts the safety mode
    await send_temperature_change_event(vtherm, 15, now - timedelta(minutes=6))
    await wait_for_local_condition(lambda: vtherm.safety_state is STATE_ON)
    await wait_for_local_condition(lambda: fake_underlying_valve.native_value == 10)

    assert vtherm.proportional_algorithm.calculated_on_percent == 1.0
    assert vtherm.on_percent == 0.1
    assert vtherm.power_percent == 10
    assert vtherm.power_manager.mean_cycle_power == pytest.approx(12.0)
    await power_percent_sensor.async_my_climate_changed()
    assert power_percent_sensor.state == pytest.approx(10.0)

    # 12 W during a 5-minute cycle -> 1.0 Wh
    vtherm._total_energy = 0  # pylint: disable=protected-access
    vtherm.incremente_energy()
    assert vtherm.total_energy == pytest.approx(1.0)

    vtherm.remove_thermostat()
