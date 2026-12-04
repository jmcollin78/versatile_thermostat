# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long, too-many-lines

""" Test the over_climate Vtherm """
from unittest.mock import AsyncMock, MagicMock, patch, call, PropertyMock
from datetime import datetime, timedelta, timezone

import logging
import pytest

from homeassistant.core import HomeAssistant, State
from homeassistant.components.climate import ClimateEntityFeature, SERVICE_SET_TEMPERATURE, SERVICE_SET_HVAC_MODE, HVACMode, HVACAction

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN

from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)
from custom_components.versatile_thermostat.underlyings import UnderlyingClimate
from custom_components.versatile_thermostat.feature_repair_incorrect_state_manager import FeatureRepairIncorrectStateManager
from custom_components.versatile_thermostat.external_manager import ExternalManager

from custom_components.versatile_thermostat.switch import (
    FollowUnderlyingTemperatureChange,
)

from .commons import *

logging.getLogger().setLevel(logging.DEBUG)


async def test_over_climate_not_initialized(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
    # fake_underlying_climate: MockClimate, -> the test consist in not finding the under climate
):
    """Test that in over_climate mode there is no error when underlying climate is not available"""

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
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            "eco_temp": 17,
            "comfort_temp": 18,
            "boost_temp": 19,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        },
    )

    entity: BaseThermostat = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert entity
    # cause the underlying climate was not found
    assert entity.is_over_climate is True
    assert entity.underlying_entity(0).is_initialized is False
    assert entity.underlying_entity(0).state_manager.get_state("climate.mock_climate") is None

    # Should not failed
    entity.update_custom_attributes()

    assert entity._attr_extra_state_attributes["specific_states"].get("messages") is not None
    assert MSG_NOT_INITIALIZED in entity._attr_extra_state_attributes["specific_states"].get("messages")
    assert "climate.mock_climate" in entity._attr_extra_state_attributes["specific_states"].get("not_initialized_entities", [])

    # try to call async_control_heating
    try:
        ret = await entity.async_control_heating()
        # an exception should be send
        assert ret is False
    except Exception:  # pylint: disable=broad-exception-caught
        assert False

    # This time the underlying will be found
    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL])
    await hass.async_block_till_done()

    await wait_for_local_condition(lambda: entity.is_initialized)

    # try to call async_control_heating
    try:
        assert await entity.async_control_heating()
    except UnknownEntity:
        assert False
    except Exception:  # pylint: disable=broad-exception-caught
        assert False

    # Should not have NOT_INITIALIZED message anymore
    entity.update_custom_attributes()
    assert MSG_NOT_INITIALIZED not in entity._attr_extra_state_attributes["specific_states"].get("messages")
    assert len(entity._attr_extra_state_attributes["specific_states"].get("not_initialized_entities", [])) == 0

    entity.remove_thermostat()


async def test_over_climate_direct_repair_does_not_wait_for_previous_command(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """A direct check does not apply the manager's command grace period."""

    now = datetime.now(tz=get_tz(hass))
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )

    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.OFF,
    )
    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    underlying = entity.underlying_entity(0)
    entity.current_state.set_hvac_mode(VThermHvacMode_HEAT)
    entity._set_now(now)
    underlying._last_command_sent_datetime = now

    with patch.object(underlying, "set_hvac_mode", return_value=True) as mock_set_hvac_mode:
        assert await underlying.check_and_repair() is True
        mock_set_hvac_mode.assert_called_once_with(VThermHvacMode_HEAT)

    entity.remove_thermostat()


@pytest.mark.parametrize("cached_mode", [VThermHvacMode_HEAT, VThermHvacMode_COOL])
@pytest.mark.parametrize("under_mode", [VThermHvacMode_OFF, VThermHvacMode_HEAT, VThermHvacMode_COOL])
@pytest.mark.parametrize("command_age_sec", [0, 2])
async def test_over_climate_repair_never_turns_on_when_thermostat_is_off(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
    cached_mode,
    under_mode,
    command_age_sec,
):
    """An OFF VTherm must never repair a climate back to a stale HEAT/COOL command."""
    now = datetime.now(tz=get_tz(hass))
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(
        hass, "mock_climate", "MockClimateName", {}, hvac_mode=VThermHvacMode_OFF, hvac_action=HVACAction.OFF
    )
    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    underlying = entity.underlying_entity(0)
    entity.current_state.set_hvac_mode(VThermHvacMode_OFF)
    entity._set_now(now)
    underlying._hvac_mode = cached_mode
    underlying._last_command_sent_datetime = now - timedelta(seconds=command_age_sec)
    observed_state = State(underlying.entity_id, str(under_mode))
    expect_repair = under_mode != VThermHvacMode_OFF

    with (
        patch.object(underlying.state_manager, "get_state", return_value=observed_state),
        patch.object(underlying, "hass_services_async_call", new_callable=AsyncMock) as mock_service_call,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later") as mock_call_later,
    ):
        assert entity.vtherm_hvac_mode == VThermHvacMode_OFF
        for _ in range(3):
            assert await underlying.check_and_repair() is expect_repair

        if expect_repair:
            assert mock_service_call.await_args_list == [
                call("climate", SERVICE_SET_HVAC_MODE, {"entity_id": underlying.entity_id, "hvac_mode": HVACMode.OFF}, blocking=False)
            ] * 3
            assert underlying._hvac_mode == VThermHvacMode_OFF
        else:
            mock_service_call.assert_not_awaited()
        mock_call_later.assert_not_called()

    entity.remove_thermostat()


@pytest.mark.parametrize(
    "under_mode, expect_repair",
    [
        (VThermHvacMode_HEAT, False),
        (VThermHvacMode_OFF, True),
    ],
)
async def test_over_climate_valve_sleep_repair(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
    under_mode,
    expect_repair,
):
    """Issue 2110: in SLEEP the TRV is expected in heat (mapped mode), nothing must be repaired nor counted."""
    now = datetime.now(tz=get_tz(hass))
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )

    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, hvac_mode=under_mode)
    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    underlying = entity.underlying_entity(0)
    entity._set_now(now + timedelta(seconds=10))

    with (
        patch.object(type(underlying), "hvac_mode", new_callable=PropertyMock, return_value=str(under_mode)),
        patch.object(type(entity), "vtherm_hvac_mode", new_callable=PropertyMock, return_value=VThermHvacMode_SLEEP),
        patch.object(type(entity), "get_underlying_hvac_mode", return_value=VThermHvacMode_HEAT),
        patch.object(underlying, "set_hvac_mode", new_callable=AsyncMock, return_value=expect_repair) as mock_set_hvac_mode,
    ):
        for _ in range(3):
            assert await underlying.check_and_repair() is expect_repair
        if expect_repair:
            assert mock_set_hvac_mode.call_count == 3
            mock_set_hvac_mode.assert_called_with(VThermHvacMode_SLEEP)
        else:
            mock_set_hvac_mode.assert_not_called()

    entity.remove_thermostat()


async def test_over_climate_repair_returns_false_when_nothing_sent(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Issue 2110: the repair is not counted when set_hvac_mode sends nothing; a plain HEAT vs off is still repaired."""
    now = datetime.now(tz=get_tz(hass))
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )

    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, hvac_mode=VThermHvacMode_OFF, hvac_action=HVACAction.OFF)
    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    underlying = entity.underlying_entity(0)
    entity.current_state.set_hvac_mode(VThermHvacMode_HEAT)
    entity._set_now(now + timedelta(seconds=10))

    with patch.object(underlying, "set_hvac_mode", new_callable=AsyncMock, return_value=False) as mock_set_hvac_mode:
        assert await underlying.check_and_repair() is False
        mock_set_hvac_mode.assert_called_once_with(VThermHvacMode_HEAT)

    with patch.object(underlying, "set_hvac_mode", new_callable=AsyncMock, return_value=True):
        assert await underlying.check_and_repair() is True

    entity.remove_thermostat()


async def test_bug_82(hass: HomeAssistant, skip_hass_states_is_state, skip_turn_on_off_heater, skip_send_event, fake_underlying_climate):
    """Test that when a underlying climate is not available the VTherm doesn't go into safety mode"""

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_CONFIG,  # 5 minutes security delay
    )

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert entity

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        # assert entity.hvac_action is HVACAction.OFF
        assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
        # assert entity.hvac_mode is None
        assert entity.target_temperature == entity.min_temp
        assert entity.preset_modes == [
            VThermPreset.NONE,
            VThermPreset.FROST,
            VThermPreset.ECO,
            VThermPreset.COMFORT,
            VThermPreset.BOOST,
        ]
        assert entity.preset_mode is VThermPreset.NONE
        assert entity.safety_manager.is_safety_detected is False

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

        # Force safety mode
        assert entity._last_ext_temperature_measure is not None
        assert entity._last_temperature_measure is not None
        assert (
            entity._last_temperature_measure.astimezone(tz) - now
        ).total_seconds() < 1
        assert (
            entity._last_ext_temperature_measure.astimezone(tz) - now
        ).total_seconds() < 1

        # Tries to turns on the Thermostat
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.hvac_mode == VThermHvacMode_HEAT

        # 2. activate security feature when date is expired
        with patch(
            "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
        ) as mock_send_event, patch(
            "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
        ):
            event_timestamp = now - timedelta(minutes=6)

            # set temperature to 15 so that on_percent will be > safety_min_on_percent (0.2)
            await send_temperature_change_event(entity, 15, event_timestamp)
            # Should stay False
            assert entity.safety_state is not STATE_ON
            assert entity.preset_mode == "none"
            # assert entity._saved_preset_mode == "none"

    entity.remove_thermostat()


async def test_underlying_change_follow(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Test that when a underlying climate target temp is changed, the VTherm change its own temperature target and switch to manual"""

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    temps = {
        VThermPreset.FROST: 7,
        VThermPreset.ECO: 16,
        VThermPreset.COMFORT: 17,
        VThermPreset.BOOST: 18,
    }

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,  # 5 minutes security delay
    )

    # Underlying is in HEAT mode but should be shutdown at startup
    fake_underlying_climate = await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.HEATING,
    )

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"
    ) as mock_underlying_set_hvac_mode:
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)

        assert entity
        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
        # because check_initial_state turns off the under
        assert entity.hvac_action is HVACAction.OFF
        assert entity.follow_underlying_temp_change is False

        follow_entity: FollowUnderlyingTemperatureChange = search_entity(
            hass,
            "switch.theoverclimatemockname_follow_underlying_temp_change",
            SWITCH_DOMAIN,
        )
        assert follow_entity is not None
        assert follow_entity.state is STATE_OFF

        # follow the underlying temp change
        follow_entity.turn_on()

        assert entity.follow_underlying_temp_change is True
        assert follow_entity.state is STATE_ON

        # Underlying should have been shutdown
        assert mock_underlying_set_hvac_mode.call_count >= 1
        mock_underlying_set_hvac_mode.assert_has_calls(
            [
                call.set_hvac_mode(VThermHvacMode_OFF, command_cause=None),
            ]
        )

        assert entity.target_temperature == entity.min_temp
        assert entity.preset_mode is VThermPreset.NONE

        # should have been called with EventType.PRESET_EVENT and EventType.HVAC_MODE_EVENT
        assert mock_send_event.call_count >= 2
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.NONE}),
                call.send_event(
                    EventType.HVAC_MODE_EVENT,
                    {"hvac_mode": VThermHvacMode_OFF},
                ),
            ]
        )

        # 1. Force preset mode
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.hvac_mode == VThermHvacMode_HEAT
        await entity.async_set_preset_mode(VThermPreset.COMFORT)
        assert entity.preset_mode == VThermPreset.COMFORT

        assert entity.is_regulated is False

        pending_callbacks = []

        def capture_debounce(hass, delay, callback):
            assert delay == 5
            pending_callbacks.append(callback)
            return lambda: None

        last_sent_temperature = entity.underlying_entity(0).last_sent_temperature
        assert last_sent_temperature is not None
        candidate_temperatures = [last_sent_temperature + 2, last_sent_temperature + 2.5, last_sent_temperature + 3]
        with patch("custom_components.versatile_thermostat.thermostat_climate.async_call_later", side_effect=capture_debounce):
            for index, candidate_temperature in enumerate(candidate_temperatures):
                await send_climate_change_event_with_temperature(
                    entity,
                    VThermHvacMode_HEAT,
                    VThermHvacMode_HEAT,
                    HVACAction.OFF,
                    HVACAction.OFF,
                    now + timedelta(seconds=index),
                    candidate_temperature,
                    True,
                    "climate.mock_climate",
                )
                assert entity.target_temperature == 17

            await send_climate_change_event_with_temperature(
                entity,
                VThermHvacMode_HEAT,
                VThermHvacMode_HEAT,
                HVACAction.OFF,
                HVACAction.OFF,
                now + timedelta(seconds=3),
                candidate_temperatures[-1],
                True,
                "climate.mock_climate",
            )
        assert entity.target_temperature == 17
        assert entity.preset_mode == VThermPreset.COMFORT
        assert len(pending_callbacks) == 3

        candidate_temperature = candidate_temperatures[-1]
        hass.states.async_set("climate.mock_climate", VThermHvacMode_HEAT, {"temperature": candidate_temperature})
        await pending_callbacks[0](None)
        await pending_callbacks[1](None)
        assert entity.target_temperature == 17
        await pending_callbacks[2](None)

        assert entity.target_temperature == candidate_temperature
        assert entity.preset_mode is VThermPreset.NONE

        await send_climate_change_event_with_temperature(
            entity,
            VThermHvacMode_HEAT,
            VThermHvacMode_HEAT,
            HVACAction.OFF,
            HVACAction.OFF,
            now + timedelta(seconds=10),
            entity.underlying_entity(0).last_sent_temperature,
            False,
            "climate.mock_climate",
        )
        assert entity.target_temperature == candidate_temperature
        assert entity.preset_mode is VThermPreset.NONE
        assert entity._underlying_temperature_status["climate.mock_climate"] == "echo_possible"

        # A return inside the TRV's reported step is ambiguous and is never adopted.
        await send_climate_change_event_with_temperature(
            entity,
            VThermHvacMode_HEAT,
            VThermHvacMode_HEAT,
            HVACAction.OFF,
            HVACAction.OFF,
            now + timedelta(seconds=11),
            entity.underlying_entity(0).last_sent_temperature + 0.05,
            True,
            "climate.mock_climate",  # the underlying climate entity id
        )
        assert entity.target_temperature == candidate_temperature
        assert entity.preset_mode is VThermPreset.NONE

    entity.remove_thermostat()


async def test_underlying_setpoint_ambiguous_without_underlying_step(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Issue #2175: when the underlying publishes no target_temp_step (e.g. Matter), the VTherm step detects an ambiguous setpoint."""
    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, hvac_mode=VThermHvacMode_OFF, hvac_action=HVACAction.OFF)

    with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
        entity.set_follow_underlying_temp_change(True)
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        under = entity.underlying_entity(0)
        entity._attr_target_temperature_step = 0.5
        under._last_sent_temperature = 29.0
        target = entity.requested_state.target_temperature

        with (
            patch.object(UnderlyingClimate, "target_temperature_step", new_callable=PropertyMock, return_value=None),
            patch("custom_components.versatile_thermostat.thermostat_climate.async_call_later", return_value=lambda: None) as call_later,
        ):
            # The TRV goes back one VTherm step (29.0 -> 28.5): ambiguous, never debounced nor adopted
            entity._consider_underlying_temperature_candidate(under, 28.5)
            assert entity._underlying_temperature_status[under.entity_id] == "ambiguous"
            assert under.entity_id not in entity._underlying_temperature_candidates
            call_later.assert_not_called()

            # Two steps away: a genuine change is still debounced
            entity._consider_underlying_temperature_candidate(under, 28.0)
            assert entity._underlying_temperature_status[under.entity_id] == "candidate_pending"
            call_later.assert_called_once()

        assert entity.requested_state.target_temperature == target
        assert entity._underlying_tracking_attempts == 0

    entity.remove_thermostat()


async def test_underlying_tracking_attempt_limit_and_external_rearm(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """The third tracking send is allowed, later sends are blocked, and external commands rearm."""
    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.OFF,
    )

    with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
        under = entity.underlying_entity(0)
        entity.set_follow_underlying_temp_change(True)

        with patch.object(under, "hass_services_async_call", new_callable=AsyncMock) as service_call:
            await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
            service_call.reset_mock()
            entity._on_external_command_received()

            for temperature in (20, 21, 22):
                assert await under.set_temperature(temperature, entity.max_temp, entity.min_temp, command_cause="underlying_tracking") is True

            assert service_call.await_count == 3
            assert entity._underlying_tracking_attempts == 3
            assert entity._underlying_tracking_suspended is True
            assert await under.set_temperature(23, entity.max_temp, entity.min_temp, command_cause="underlying_tracking") is False
            assert service_call.await_count == 3

            entity._underlying_tracking_attempts = 2
            entity._underlying_tracking_suspended = True
            with patch.object(entity, "update_states", new=AsyncMock()):
                await entity.async_set_hvac_mode(VThermHvacMode_HEAT, _external_command=False)
            assert entity._underlying_tracking_attempts == 2
            assert entity._underlying_tracking_suspended is True

            await entity.async_set_temperature(temperature=entity.target_temperature + 1)
            assert entity._underlying_tracking_attempts == 0
            assert entity._underlying_tracking_suspended is False
            assert service_call.await_count == 4

            entity._underlying_tracking_attempts = 3
            entity._underlying_tracking_suspended = True
            await entity.async_set_temperature(temperature=entity.requested_state.target_temperature)
            assert entity._underlying_tracking_attempts == 0
            assert entity._underlying_tracking_suspended is False

    entity.remove_thermostat()


async def test_underlying_removal_cancels_pending_temperature_candidate(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Removing a TRV cancels its pending debounce callback."""
    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, hvac_mode=VThermHvacMode_OFF, hvac_action=HVACAction.OFF)

    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
    under = entity.underlying_entity(0)
    entity._on_external_command_received()
    under._last_sent_temperature = entity.target_temperature
    cancelled = []

    def capture_debounce(hass, delay, callback):
        assert delay == 5
        return lambda: cancelled.append(callback)

    with patch("custom_components.versatile_thermostat.thermostat_climate.async_call_later", side_effect=capture_debounce):
        entity._consider_underlying_temperature_candidate(under, entity.target_temperature + 2)
        assert under.entity_id in entity._underlying_temperature_candidates

        await under._underlying_changed(under.entity_id, None)

    assert under.entity_id not in entity._underlying_temperature_candidates
    assert len(cancelled) == 1
    assert entity._underlying_temperature_status[under.entity_id] == "cancelled"
    entity.remove_thermostat()


async def test_underlying_action_change_keeps_pending_temperature_candidate(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """A TRV change is tracked before any VTherm send; hvac_action does not cancel it."""

    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, hvac_mode=VThermHvacMode_HEAT, hvac_action=HVACAction.OFF)

    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
    under = entity.underlying_entity(0)
    entity.set_follow_underlying_temp_change(True)
    assert entity._underlying_tracking_suspended is False
    under._last_sent_temperature = None
    callbacks = []

    def capture_debounce(hass, delay, callback):
        assert delay == 5
        callbacks.append(callback)
        return lambda: None

    candidate_temperature = entity.target_temperature + 2
    hass.states.async_set(under.entity_id, VThermHvacMode_HEAT, {"temperature": candidate_temperature})
    await hass.async_block_till_done()
    entity._on_external_command_received()
    under._last_sent_temperature = None
    with patch("custom_components.versatile_thermostat.thermostat_climate.async_call_later", side_effect=capture_debounce):
        entity._consider_underlying_temperature_candidate(under, candidate_temperature)
        assert under.entity_id in entity._underlying_temperature_candidates
        assert entity._underlying_temperature_status[under.entity_id] == "candidate_pending"
        candidate_version = entity._underlying_temperature_candidates[under.entity_id]["version"]

        await entity.underlying_changed(
            under,
            None,
            HVACAction.HEATING,
            None,
            None,
            State(under.entity_id, VThermHvacMode_HEAT, {"hvac_action": HVACAction.HEATING}),
            State(under.entity_id, VThermHvacMode_HEAT, {"hvac_action": HVACAction.OFF}),
        )

    assert len(callbacks) == 1
    assert entity._underlying_temperature_candidates[under.entity_id]["version"] == candidate_version
    hass.states.async_set(under.entity_id, VThermHvacMode_HEAT, {"temperature": candidate_temperature})
    await callbacks[0](None)
    assert under.entity_id not in entity._underlying_temperature_candidates
    assert entity.requested_state.target_temperature == candidate_temperature
    assert entity._underlying_temperature_status[under.entity_id] == "accepted"
    entity.remove_thermostat()


async def test_underlying_tracking_budget_counts_hvac_mode_attempts(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """A tracking-induced HVAC command uses the shared physical-attempt budget."""
    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.OFF,
    )

    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
    under = entity.underlying_entity(0)
    entity._on_external_command_received()
    entity._underlying_tracking_attempts = 2
    with patch.object(under, "hass_services_async_call", new_callable=AsyncMock) as service_call:
        assert await under.set_hvac_mode(VThermHvacMode_HEAT, command_cause="underlying_tracking") is True
        # HEAT is not sent on its own: it waits for the next set_temperature, but the attempt is counted
        assert service_call.await_count == 0
        assert under._mode_not_sent
        assert under._hvac_mode == VThermHvacMode_HEAT
        assert entity._underlying_tracking_attempts == 3
        assert entity._underlying_tracking_suspended is True

        last_underlying_mode = under._hvac_mode
        assert await under.set_hvac_mode(VThermHvacMode_COOL, command_cause="underlying_tracking") is False
        assert service_call.await_count == 0
        assert under._mode_not_sent
        assert under._hvac_mode == VThermHvacMode_HEAT
        assert under._hvac_mode == last_underlying_mode

    entity.remove_thermostat()


async def test_internal_intention_cancels_pending_underlying_candidate(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """An internal preset change cancels the debounce and makes its queued callback inert."""
    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.OFF,
    )

    with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
        entity.set_follow_underlying_temp_change(True)
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        under = entity.underlying_entity(0)

        callbacks = []
        cancellations = []

        def capture_debounce(hass, delay, callback):
            assert delay == 5
            callbacks.append(callback)
            return lambda: cancellations.append(callback)

        candidate_temperature = entity.target_temperature + 3
        with patch("custom_components.versatile_thermostat.thermostat_climate.async_call_later", side_effect=capture_debounce):
            await send_climate_change_event_with_temperature(
                entity,
                VThermHvacMode_HEAT,
                VThermHvacMode_HEAT,
                HVACAction.OFF,
                HVACAction.OFF,
                datetime.now(get_tz(hass)),
                candidate_temperature,
                False,
                under.entity_id,
            )

        assert under.entity_id in entity._underlying_temperature_candidates
        await entity.async_set_preset_mode_internal(VThermPreset.ECO)
        await entity.update_states(force=True)

        assert under.entity_id not in entity._underlying_temperature_candidates
        assert callbacks[0] in cancellations
        await callbacks[0](None)
        assert entity.requested_state.target_temperature != candidate_temperature
        assert entity.requested_state.preset is VThermPreset.ECO

    entity.remove_thermostat()


async def test_auto_start_stop_preserves_underlying_tracking_cause(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """An auto-start/stop transition must not strip the internal tracking cause."""
    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.OFF,
    )

    with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
        entity.auto_start_stop_manager._is_auto_stop_detected = False
        with (
            patch.object(entity.auto_start_stop_manager, "refresh_state", new=AsyncMock(return_value=True)),
            patch.object(entity, "update_states", new=AsyncMock()) as update_states,
        ):
            await entity.async_control_heating(_command_cause="underlying_tracking")

        update_states.assert_awaited_once_with(force=True, _command_cause="underlying_tracking")

    entity.remove_thermostat()


async def test_misaligned_underlying_mode_does_not_drop_temperature_change(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """A rejected HVAC-mode update must not discard the same event's setpoint."""
    temps = {VThermPreset.FROST: 7, VThermPreset.ECO: 16, VThermPreset.COMFORT: 17, VThermPreset.BOOST: 18}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_OFF,
        hvac_action=HVACAction.OFF,
    )

    with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)
        entity.set_follow_underlying_temp_change(True)
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        other_underlying = entity.underlying_entity(0)
        assert other_underlying.hvac_mode != entity.vtherm_hvac_mode

        reported_underlying = MagicMock()
        reported_underlying.entity_id = "climate.second_underlying"
        reported_underlying.sent_off_recently.return_value = False
        new_state = State("climate.second_underlying", VThermHvacMode_HEAT, {"temperature": 23})
        old_state = State("climate.second_underlying", VThermHvacMode_OFF, {"temperature": 20})
        with patch.object(entity, "_consider_underlying_temperature_candidate") as consider_candidate:
            await entity.underlying_changed(
                reported_underlying,
                VThermHvacMode_HEAT,
                None,
                23,
                None,
                new_state,
                old_state,
            )

        assert any(candidate_call.args[1] == 23 for candidate_call in consider_candidate.call_args_list)
        assert entity.requested_state.hvac_mode is VThermHvacMode_HEAT

    entity.remove_thermostat()


async def test_underlying_change_not_follow(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Test that when a underlying climate target temp is changed, the VTherm change its own temperature target and switch to manual"""

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    temps = {
        VThermPreset.FROST: 7,
        VThermPreset.ECO: 16,
        VThermPreset.COMFORT: 17,
        VThermPreset.BOOST: 18,
    }

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,  # 5 minutes security delay
    )

    # Underlying is in HEAT mode but should be shutdown at startup
    fake_underlying_climate = await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_HEAT,
        hvac_action=HVACAction.HEATING,
    )

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"
    ) as mock_underlying_set_hvac_mode:
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)

        assert entity

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
        # because check_initial_state turns off the under
        assert entity.hvac_action is HVACAction.HEATING
        assert entity.target_temperature == 15
        await send_climate_change_event_with_temperature(
            entity,
            VThermHvacMode_HEAT,
            VThermHvacMode_HEAT,
            HVACAction.OFF,
            HVACAction.OFF,
            now + timedelta(seconds=11),
            21,
            False,
            "climate.mock_climate",  # the underlying climate entity id
        )
        assert entity.target_temperature == entity.min_temp
        assert entity.preset_mode is VThermPreset.NONE

        # default value
        assert entity.follow_underlying_temp_change is False

        follow_entity: FollowUnderlyingTemperatureChange = search_entity(
            hass,
            "switch.theoverclimatemockname_follow_underlying_temp_change",
            SWITCH_DOMAIN,
        )
        assert follow_entity is not None
        assert follow_entity.state is STATE_OFF

        # follow the underlying temp change
        follow_entity.turn_off()

        assert entity.follow_underlying_temp_change is False
        assert follow_entity.state is STATE_OFF

        # 1. Force preset mode
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.hvac_mode == VThermHvacMode_HEAT
        await entity.async_set_preset_mode(VThermPreset.COMFORT)
        assert entity.preset_mode == VThermPreset.COMFORT
        assert entity.target_temperature == 17

        # 2. Change the target temp of underlying thermostat at 11 sec later to avoid temporal filter
        event_timestamp = now + timedelta(seconds=30)
        await send_climate_change_event_with_temperature(
            entity,
            VThermHvacMode_HEAT,
            VThermHvacMode_HEAT,
            HVACAction.OFF,
            HVACAction.OFF,
            event_timestamp,
            21,
            True,
            "climate.mock_climate",  # the underlying climate entity id
        )
        # Should NOT have been switched to Manual preset
        assert entity.target_temperature == 17
        assert entity.preset_mode == VThermPreset.COMFORT

    entity.remove_thermostat()


async def test_bug_615(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Test that when a underlying climate target temp is changed, the VTherm don't change its own temperature target if no
    target_temperature have already been sent"""

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,  # 5 minutes security delay
    )

    # Underlying is in HEAT mode but should be shutdown at startup
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT, VThermHvacMode_FAN_ONLY],
        hvac_mode=VThermHvacMode_HEAT,
        hvac_action=HVACAction.HEATING,
    )

    # fake_underlying_climate = MockClimate(hass, "mockUniqueId", "MockClimateName", {}, VThermHvacMode_HEAT, HVACAction.HEATING)

    # 1. create the thermostat
    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"):
        vtherm = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert vtherm

        assert vtherm.name == "TheOverClimateMockName"
        assert vtherm.is_over_climate is True
        assert vtherm.vtherm_hvac_mode is VThermHvacMode_OFF
        # because check_initial_state turns off the under
        await wait_for_local_condition(
            lambda: vtherm.hvac_action is HVACAction.OFF, hass=hass
        )
        assert vtherm.hvac_action is HVACAction.OFF

        # Force a preset_mode without sending a temperature (as it was restored with a preset)
        # vtherm._attr_preset_mode = VThermPreset.BOOST
        vtherm.current_state.set_preset(VThermPreset.BOOST)

        assert vtherm.target_temperature == vtherm.min_temp
        assert vtherm.preset_mode == VThermPreset.BOOST

    with patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"
    ) as mock_underlying_set_hvac_mode:
        # 2. Change the target temp of underlying thermostat at now + 1 min
        now = now + timedelta(minutes=1)
        await send_climate_change_event_with_temperature(
            vtherm,
            VThermHvacMode_OFF,
            VThermHvacMode_OFF,
            HVACAction.OFF,
            HVACAction.OFF,
            now,
            25,
            True,
            "climate.mock_climate",  # the underlying climate entity id
        )
        # Should NOT have been taken the new target temp nor have change the preset
        assert vtherm.target_temperature == vtherm.min_temp
        assert vtherm.preset_mode == VThermPreset.BOOST

        mock_underlying_set_hvac_mode.assert_not_called()

    vtherm.remove_thermostat()


async def test_bug_508(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Test that it not possible to set the target temperature under the min_temp setting"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # default value are min 15°, max 31°, step 0.1
        data=PARTIAL_CLIMATE_CONFIG,  # 5 minutes security delay
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # creates manually a climate with temperature range feature
    # Min_temp is 10 and max_temp is 31 and features contains TARGET_TEMPERATURE_RANGE
    fake_underlying_climate = MagicMockClimateWithTemperatureRange(unique_id="mock_climate")
    await register_mock_entity(hass, fake_underlying_climate, CLIMATE_DOMAIN)
    set_entity_states_from_entity(hass, fake_underlying_climate)

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"), patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert entity

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
        # The VTherm value and not the underlying value
        assert entity.target_temperature_step == 0.1
        assert entity.target_temperature == entity.min_temp
        assert entity.is_regulated is True
        assert entity.is_initialized is True

        assert mock_service_call.call_count >= 1  # initial set hvac_mode off at startup

        # Set the hvac_mode to HEAT
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)

        now = now + timedelta(minutes=3)  # avoid temporal filter
        entity._set_now(now)

        # Not In the accepted interval -> should be converted into 10 (the min) and send with target_temp_high and target_temp_low
        await entity.async_set_temperature(temperature=8.5)

        # MagicMock climate is already HEAT by default. So there is no SET_HAVC_MODE call
        assert mock_service_call.call_count >= 2  # set temperature recalculate now
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "climate",
                    SERVICE_SET_TEMPERATURE,
                    {
                        "entity_id": "climate.mock_climate",
                        # "temperature": 17.5,
                        "target_temp_high": 10,
                        "target_temp_low": 10,
                    },
                    False,
                    None,
                    None,
                    False,
                ),
            ]
        )

    with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        # Not In the accepted interval -> should be converted into 10 (the min) and send with target_temp_high and target_temp_low
        now = now + timedelta(minutes=3)  # avoid temporal filter
        entity._set_now(now)

        await entity.async_set_temperature(temperature=32)

        # MagicMock climate is already HEAT by default. So there is no SET_HAVC_MODE call
        assert mock_service_call.call_count >= 1  # set temperature recalculate
        mock_service_call.assert_has_calls(
            [
                call.async_call(
                    "climate",
                    SERVICE_SET_TEMPERATURE,
                    {
                        "entity_id": "climate.mock_climate",
                        "target_temp_high": 31,
                        "target_temp_low": 31,
                    },
                    False,
                    None,
                    None,
                    False,
                ),
            ]
        )

    entity.remove_thermostat()


async def test_bug_524(hass: HomeAssistant, skip_hass_states_is_state):
    """Test when switching from Cool to Heat the new temperature in Heat mode should be used"""

    # vtherm_api: VersatileThermostatAPI = VersatileThermostatAPI.get_vtherm_api(hass)

    # The temperatures to set
    temps = {
        "frost": 7.0,
        "eco": 17.0,
        "comfort": 19.0,
        "boost": 21.0,
        "eco_ac": 27.0,
        "comfort_ac": 25.0,
        "boost_ac": 23.0,
        "frost_away": 7.1,
        "eco_away": 17.1,
        "comfort_away": 19.1,
        "boost_away": 21.1,
        "eco_ac_away": 27.1,
        "comfort_ac_away": 25.1,
        "boost_ac_away": 23.1,
    }

    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="overClimateUniqueId",
        data={
            CONF_NAME: "overClimate",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: True,
            CONF_PRESENCE_SENSOR: "binary_sensor.presence_sensor",
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_AUTO_FAN_MODE: CONF_AUTO_FAN_TURBO,
            CONF_AC_MODE: True,
        },
        # | temps,
    )

    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT, VThermHvacMode_FAN_ONLY],
    )

    vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")

    assert vtherm is not None

    # We search for NumberEntities
    for preset_name, value in temps.items():

        await set_climate_preset_temp(vtherm, preset_name, value)

        temp_entity: NumberEntity = search_entity(
            hass,
            "number.overclimate_preset_" + preset_name + PRESET_TEMP_SUFFIX,
            NUMBER_DOMAIN,
        )
        assert temp_entity
        # Because set_value is not implemented in Number class (really don't understand why...)
        assert temp_entity.state == value

    # 1. Set mode to Heat and preset to Comfort
    await send_presence_change_event(vtherm, True, False, datetime.now())
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()

    assert vtherm.target_temperature == 19.0

    # 2. Only change the HVAC_MODE (and keep preset to comfort)
    await vtherm.async_set_hvac_mode(VThermHvacMode_COOL)
    await hass.async_block_till_done()
    assert vtherm.target_temperature == 25.0

    # 3. Only change the HVAC_MODE (and keep preset to comfort)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await hass.async_block_till_done()
    assert vtherm.target_temperature == 19.0

    # 4. Change presence to off
    await send_presence_change_event(vtherm, False, True, datetime.now())
    await hass.async_block_till_done()
    assert vtherm.target_temperature == 19.1

    # 5. Change hvac_mode to AC
    await vtherm.async_set_hvac_mode(VThermHvacMode_COOL)
    await hass.async_block_till_done()
    assert vtherm.target_temperature == 25.1

    # 6. Change presence to on
    await send_presence_change_event(vtherm, True, False, datetime.now())
    await hass.async_block_till_done()
    assert vtherm.target_temperature == 25

    vtherm.remove_thermostat()

async def test_ignore_temp_outside_minmax_range(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Test that when a underlying climate target temp is changed, the VTherm ignores the target temp if it is outside the min/max range"""

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    temps = {
        VThermPreset.FROST: 7,
        VThermPreset.ECO: 16,
        VThermPreset.COMFORT: 17,
        VThermPreset.BOOST: 18,
    }

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,  # 5 minutes security delay
    )

    # Underlying is in HEAT mode but should be shutdown at startup
    fake_underlying_climate = await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_HEAT,
        hvac_action=HVACAction.HEATING,
    )
    # fake_underlying_climate = MockClimate(hass, "mockUniqueId", "MockClimateName", {}, VThermHvacMode_HEAT, HVACAction.HEATING)

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_hvac_mode"
    ) as mock_underlying_set_hvac_mode:
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname", temps)

        assert entity

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
        # because in MockClimate HVACAction is HEATING if hvac_mode is not set and set_hvac_mode is mocked
        assert entity.hvac_action is HVACAction.HEATING
        # Underlying should have been shutdown
        assert mock_underlying_set_hvac_mode.call_count >= 1
        mock_underlying_set_hvac_mode.assert_has_calls(
            [
                call.set_hvac_mode(VThermHvacMode_OFF, command_cause=None),
            ]
        )

        assert entity.target_temperature == entity.min_temp
        assert entity.preset_mode is VThermPreset.NONE

        # should have been called with EventType.PRESET_EVENT and EventType.HVAC_MODE_EVENT
        assert mock_send_event.call_count >= 1
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.NONE}),
                call.send_event(
                    EventType.HVAC_MODE_EVENT,
                    {"hvac_mode": VThermHvacMode_OFF},
                ),
            ]
        )

        # 1. VTherm must follow the underlying's temperature changes
        follow_entity: FollowUnderlyingTemperatureChange = search_entity(
            hass,
            "switch.theoverclimatemockname_follow_underlying_temp_change",
            SWITCH_DOMAIN,
        )

        # follow the underlying temp change
        follow_entity.turn_on()

        assert entity.follow_underlying_temp_change is True
        assert follow_entity.state is STATE_ON

        # 2. Force preset mode
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.hvac_mode == VThermHvacMode_HEAT
        await entity.async_set_preset_mode(VThermPreset.COMFORT)
        assert entity.preset_mode == VThermPreset.COMFORT

        # 3. Try to set the target temperature to a below min_temp -> should be ignored
        # Wait 11 sec
        event_timestamp = now + timedelta(seconds=11)
        assert entity.is_regulated is False
        await send_climate_change_event_with_temperature(
            entity,
            VThermHvacMode_HEAT,
            VThermHvacMode_HEAT,
            HVACAction.HEATING,
            HVACAction.HEATING,
            event_timestamp,
            entity.min_temp - 1,
            True,
            "climate.mock_climate",  # the underlying climate entity id
        )
        assert entity.target_temperature == 17

        # 4. Try to set the target temperature to a above max_temp -> should be ignored
        event_timestamp = event_timestamp + timedelta(seconds=11)
        assert entity.is_regulated is False
        await send_climate_change_event_with_temperature(
            entity,
            VThermHvacMode_HEAT,
            VThermHvacMode_HEAT,
            HVACAction.HEATING,
            HVACAction.HEATING,
            event_timestamp,
            entity.max_temp + 1,
            True,
            "climate.mock_climate",  # the underlying climate entity id
        )
        assert entity.target_temperature == 17

        # 5. Switch off the VTherm and receive an event from the underlying with a temp to be ignored,
        # but an HVACAction to be taken into account
        await entity.async_set_hvac_mode(VThermHvacMode_OFF)
        assert entity.hvac_mode == VThermHvacMode_OFF

        fake_underlying_climate.set_hvac_mode(VThermHvacMode_OFF)
        fake_underlying_climate.set_hvac_action(HVACAction.IDLE)

        event_timestamp = event_timestamp + timedelta(seconds=11)
        await send_climate_change_event_with_temperature(
            entity,
            VThermHvacMode_OFF,
            VThermHvacMode_HEAT,
            HVACAction.IDLE,
            HVACAction.HEATING,
            event_timestamp,
            entity.min_temp - 1,
            True,
            "climate.mock_climate",  # the underlying climate entity id
        )
        assert entity.target_temperature == 17
        assert entity.hvac_action == HVACAction.IDLE

    entity.remove_thermostat()

async def test_manual_hvac_off_should_take_the_lead_over_window(
    hass: HomeAssistant, skip_hass_states_is_state
):
    """Test than a manual hvac_off is taken into account over a window hvac_off"""

    # The temperatures to set
    temps = {
        "frost": 7.0,
        "eco": 17.0,
        "comfort": 19.0,
        "boost": 21.0,
        "eco_ac": 27.0,
        "comfort_ac": 25.0,
        "boost_ac": 23.0,
        "frost_away": 7.1,
        "eco_away": 17.1,
        "comfort_away": 19.1,
        "boost_away": 21.1,
        "eco_ac_away": 27.1,
        "comfort_ac_away": 25.1,
        "boost_ac_away": 23.1,
    }

    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="overClimateUniqueId",
        data={
            CONF_NAME: "overClimate",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_USE_WINDOW_FEATURE: True,
            CONF_WINDOW_SENSOR: "binary_sensor.window_sensor",
            CONF_WINDOW_DELAY: 10,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_AUTO_START_STOP_FEATURE: True,
            CONF_USE_PRESENCE_FEATURE: True,
            CONF_PRESENCE_SENSOR: "binary_sensor.presence_sensor",
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_AUTO_FAN_MODE: CONF_AUTO_FAN_TURBO,
            CONF_AC_MODE: True,
            CONF_AUTO_START_STOP_LEVEL: AUTO_START_STOP_LEVEL_FAST,
        },
    )

    fake_underlying_climate = await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "mock_climate",
        {},
        hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT],
    )

    vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")

    assert vtherm is not None

    # Initialize all temps
    await set_all_climate_preset_temp(hass, vtherm, temps, "overclimate")

    # Check correct initialization of auto_start_stop attributes
    assert vtherm._attr_extra_state_attributes["auto_start_stop_manager"]["auto_start_stop_level"] == AUTO_START_STOP_LEVEL_FAST

    assert vtherm.auto_start_stop_manager.auto_start_stop_level == AUTO_START_STOP_LEVEL_FAST
    enable_entity = search_entity(hass, "switch.overclimate_enable_auto_start_stop", SWITCH_DOMAIN)
    assert enable_entity is not None
    assert enable_entity.state == STATE_ON

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # 1. Set mode to Heat and preset to Comfort and close the window
    await send_window_change_event(vtherm, False, False, now, False)
    await send_presence_change_event(vtherm, True, False, now)
    await send_temperature_change_event(vtherm, 18, now, True)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()

    assert vtherm.target_temperature == 19.0
    # VTherm should be heating
    assert vtherm.hvac_mode == VThermHvacMode_HEAT
    # VTherm window_state should be off
    assert vtherm.window_state == STATE_UNKNOWN  # Cause try_condition is not called

    # 2. Open the window and wait for the delay
    now = now + timedelta(minutes=2)
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "homeassistant.helpers.condition.state", return_value=True
    ):
        vtherm._set_now(now)
        try_function = await send_window_change_event(
            vtherm, True, False, now, sleep=False
        )

        await try_function(None)

        # Nothing should have change (window event is ignoed as we are already OFF)
        assert vtherm.hvac_mode == VThermHvacMode_OFF
        assert vtherm.hvac_off_reason == HVAC_OFF_REASON_WINDOW_DETECTION
        # assert vtherm._saved_hvac_mode == VThermHvacMode_HEAT

        assert mock_send_event.call_count == 1

        assert vtherm.window_state == STATE_ON

    # 3. Turn off manually the VTherm. This should be taken into account
    now = now + timedelta(minutes=1)
    vtherm._set_now(now)
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event:
        await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
        await wait_for_local_condition(lambda: vtherm.hvac_off_reason == HVAC_OFF_REASON_MANUAL)

        # Should be off with reason MANUAL
        assert vtherm.hvac_mode == VThermHvacMode_OFF
        # Window state should not change
        assert vtherm.window_state == STATE_ON

        # We were already in OFF
        assert mock_send_event.call_count == 0
        # mock_send_event.assert_has_calls(
        #     [
        #         call(EventType.HVAC_MODE_EVENT, {"hvac_mode": VThermHvacMode_OFF}),
        #     ]
        # )

    # 4. close the window -> we should stay off reason manual
    now = now + timedelta(minutes=1)
    vtherm._set_now(now)
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "homeassistant.helpers.condition.state", return_value=True
    ):
        try_function = await send_window_change_event(
            vtherm, False, True, now, sleep=False
        )

        await try_function(None)

        # The VTherm should turn on and off again due to auto-start-stop
        assert vtherm.hvac_mode == VThermHvacMode_OFF
        assert vtherm.hvac_off_reason is HVAC_OFF_REASON_MANUAL
        # assert vtherm._saved_hvac_mode == VThermHvacMode_OFF

        assert vtherm.window_state == STATE_OFF
        assert mock_send_event.call_count == 0

    vtherm.remove_thermostat()

async def test_multi_climate(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Test that when temperature changes, the regulated temperature is sent to all 3 underlying climates.
    This test is designed to reproduce a bug where only the first underlying gets the regulated temperature update.
    """

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # Create a VTherm over_climate with 3 underlying climates
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            # 3 underlying climates
            CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2", "climate.mock_climate3"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_STRONG,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_FAN_MODE: CONF_AUTO_FAN_NONE,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        },
    )

    # Create 3 underlying climates
    fake_underlying_climate1 = await create_and_register_mock_climate(
        hass,
        "mock_climate1",
        "MockClimateName1",
        {},
    )
    fake_underlying_climate2 = await create_and_register_mock_climate(
        hass,
        "mock_climate2",
        "MockClimateName2",
        {},
    )
    fake_underlying_climate3 = await create_and_register_mock_climate(
        hass,
        "mock_climate3",
        "MockClimateName3",
        {},
    )

    # 1. Create the VTherm
    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

    assert entity
    assert entity.name == "TheOverClimateMockName"
    assert entity.is_over_climate is True
    assert entity.is_regulated is True
    assert len(entity._underlyings) == 3

    # Initialize temperatures for presets
    await set_all_climate_preset_temp(hass, entity, default_temperatures, "theoverclimatemockname")

    # 2. Set the VTherm in heating mode with preset comfort (target temp = 19°C)
    # Set initial temperatures: room at 17°C (need heating), external at 10°C
    await send_temperature_change_event(entity, 17, now, True)
    await send_ext_temperature_change_event(entity, 10, now, True)

    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()

    assert entity.hvac_mode == VThermHvacMode_HEAT
    assert entity.preset_mode == VThermPreset.COMFORT
    assert entity.target_temperature == 19.0
    assert entity.current_temperature == 17.0

    # 3. Verify regulated temperature is sent to all 3 underlyings
    now = now + timedelta(minutes=3)  # Wait to avoid temporal filter
    entity._set_now(now)

    with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        # Force regulation calculation
        await entity._send_regulated_temperature(force=True)
        await hass.async_block_till_done()

        # Check regulated temperature was sent to all 3 underlying climates
        regulated_temp = entity.regulated_target_temp
        assert regulated_temp is not None
        logging.getLogger().info("Regulated target temp after initial heating: %s", regulated_temp)

        # Count calls to set_temperature for climate domain
        set_temp_calls = [c for c in mock_service_call.call_args_list if c[0][0] == "climate" and c[0][1] == SERVICE_SET_TEMPERATURE]
        logging.getLogger().info("set_temperature calls: %s", set_temp_calls)

        assert len(set_temp_calls) == 3, f"Expected 3 set_temperature calls, got {len(set_temp_calls)}"

        # Verify each underlying received the call with the correct regulated temperature
        entity_ids_called = [c[0][2]["entity_id"] for c in set_temp_calls]
        assert "climate.mock_climate1" in entity_ids_called
        assert "climate.mock_climate2" in entity_ids_called
        assert "climate.mock_climate3" in entity_ids_called

        # Verify the temperature sent is the regulated temperature
        for call_args in set_temp_calls:
            temp_sent = call_args[0][2]["temperature"]
            assert temp_sent == regulated_temp, f"Temperature sent ({temp_sent}) should be the regulated temp ({regulated_temp})"

    # 4. Change room temperature to trigger a new regulated temperature calculation
    now = now + timedelta(minutes=3)  # Wait to avoid temporal filter
    entity._set_now(now)

    old_regulated_temp = entity.regulated_target_temp

    with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        # Change room temperature from 17 to 19 (closer to target, should reduce regulated temp)
        await send_temperature_change_event(entity, 19, now, True)
        await hass.async_block_till_done()

        # 5. Verify the NEW regulated temperature is sent to ALL 3 underlying climates
        new_regulated_temp = entity.regulated_target_temp
        logging.getLogger().info("Old regulated temp: %s, New regulated temp: %s", old_regulated_temp, new_regulated_temp)

        # Regulated temp should have changed (lower since room temp increased)
        assert new_regulated_temp != old_regulated_temp, "Regulated temp should have changed"

        # Count calls to set_temperature for climate domain
        set_temp_calls = [c for c in mock_service_call.call_args_list if c[0][0] == "climate" and c[0][1] == SERVICE_SET_TEMPERATURE]
        logging.getLogger().info("set_temperature calls after temp change: %s", set_temp_calls)

        # THIS IS THE BUG: Only 1 call is made instead of 3
        # The bug is that the return statement inside the for loop exits after the first underlying
        assert len(set_temp_calls) == 3, f"Expected 3 set_temperature calls for all underlyings, got {len(set_temp_calls)}. BUG: only first underlying was updated!"

        # Verify each underlying received the new regulated temperature
        entity_ids_called = [c[0][2]["entity_id"] for c in set_temp_calls]
        assert "climate.mock_climate1" in entity_ids_called, "climate.mock_climate1 should have been called"
        assert "climate.mock_climate2" in entity_ids_called, "climate.mock_climate2 should have been called"
        assert "climate.mock_climate3" in entity_ids_called, "climate.mock_climate3 should have been called"

        # Verify the temperature sent is the NEW regulated temperature
        for call_args in set_temp_calls:
            temp_sent = call_args[0][2]["temperature"]
            assert temp_sent == new_regulated_temp, f"Temperature sent ({temp_sent}) should be the new regulated temp ({new_regulated_temp})"

    entity.remove_thermostat()


@pytest.mark.parametrize(
    "attributes",
    [
        pytest.param(
            {"target_temperature_high": 26.0, "target_temperature_low": 18.0},
            id="legacy-keys",
        ),
        pytest.param(
            {
                "target_temperature_high": 26.0,
                "target_temperature_low": 18.0,
                "target_temp_high": 29.0,
                "target_temp_low": 16.0,
            },
            id="both-key-formats",
        ),
        pytest.param(
            {"target_temp_high": 29.0, "target_temp_low": 16.0},
            id="current-keys-only",
        ),
        pytest.param(
            {"target_temperature_high": 26.0, "target_temp_low": 16.0},
            id="mixed-keys",
        ),
        pytest.param({}, id="no-bounds"),
    ],
)
async def test_underlying_climate_target_temperature_bounds_are_not_exposed(hass: HomeAssistant, attributes):
    """The underlying climate wrapper does not expose target temperature bounds."""
    thermostat = MagicMock(spec=ThermostatOverClimate)
    under = UnderlyingClimate(hass, thermostat, "climate.mock_climate")
    under._is_initialized = True
    under._state_manager.get_state = MagicMock(return_value=State("climate.mock_climate", HVACMode.OFF, attributes=attributes))

    assert under.target_temperature_high is None
    assert under.target_temperature_low is None


@pytest.mark.parametrize(
    "last_sent_temperature, regulated_target_temperature, target_temperature, expected_temperature",
    [
        (23.0, 24.0, 28.0, 23.0),
        (None, 24.0, 28.0, 24.0),
        (None, None, 28.0, 28.0),
        (None, None, None, None),
    ],
)
async def test_delayed_temperature_resend_uses_effective_setpoint(
    hass: HomeAssistant,
    last_sent_temperature,
    regulated_target_temperature,
    target_temperature,
    expected_temperature,
):
    thermostat = MagicMock(spec=ThermostatOverClimate)
    thermostat.external_manager = ExternalManager(thermostat)
    thermostat.get_underlying_hvac_mode.side_effect = lambda hvac_mode: hvac_mode
    # the delayed repair only runs while the VTherm still expects heat or cool
    thermostat.vtherm_hvac_mode = VThermHvacMode_HEAT
    thermostat.now = datetime.now(tz=get_tz(hass))
    thermostat.target_temperature = target_temperature
    thermostat.regulated_target_temperature = regulated_target_temperature
    thermostat.power_manager.check_power_available = AsyncMock(return_value=(True, None))

    under = UnderlyingClimate(hass, thermostat, "climate.mock_climate")
    under._is_initialized = True
    under._last_sent_temperature = last_sent_temperature
    under._state_manager.get_state = MagicMock(
        return_value=State(
            "climate.mock_climate",
            HVACMode.OFF,
            attributes={
                "supported_features": ClimateEntityFeature.TARGET_TEMPERATURE,
                "min_temp": 15.0,
                "max_temp": 30.0,
            },
        )
    )

    callback = None

    def capture_callback(_hass, delay, scheduled_callback):
        nonlocal callback
        assert delay == 2
        callback = scheduled_callback
        return MagicMock()

    with patch.object(under, "hass_services_async_call", new_callable=AsyncMock) as mock_service_call, patch(
        "custom_components.versatile_thermostat.underlyings.async_call_later",
        side_effect=capture_callback,
    ):
        assert await under.set_hvac_mode(VThermHvacMode_HEAT)
        assert callback is not None
        await callback(None)

    set_temperature_calls = [call_args for call_args in mock_service_call.await_args_list if call_args.args[1] == SERVICE_SET_TEMPERATURE]
    if expected_temperature is None:
        assert set_temperature_calls == []
    else:
        assert len(set_temperature_calls) == 1
        assert set_temperature_calls[0].args[2] == {
            "entity_id": "climate.mock_climate",
            "temperature": expected_temperature,
        }


async def test_delayed_temperature_resend_cancelled_on_hvac_off(hass: HomeAssistant):
    """A HEAT -> OFF sequence must cancel the pending temperature resend scheduled by HEAT,
    otherwise a set_temperature is sent to an underlying that is off (and wakes up e.g. a Sonoff TRVZB)"""
    thermostat = MagicMock(spec=ThermostatOverClimate)
    thermostat.external_manager = ExternalManager(thermostat)
    thermostat.get_underlying_hvac_mode.side_effect = lambda hvac_mode: hvac_mode
    thermostat.now = datetime.now(tz=get_tz(hass))
    thermostat.target_temperature = 20.0
    thermostat.regulated_target_temperature = 20.0
    thermostat.power_manager.check_power_available = AsyncMock(return_value=(True, None))

    under = UnderlyingClimate(hass, thermostat, "climate.mock_climate")
    under._is_initialized = True
    under._state_manager.get_state = MagicMock(
        return_value=State(
            "climate.mock_climate",
            HVACMode.HEAT,
            attributes={
                "supported_features": ClimateEntityFeature.TARGET_TEMPERATURE,
                "min_temp": 15.0,
                "max_temp": 30.0,
            },
        )
    )

    cancel_resend = MagicMock()

    with patch.object(under, "hass_services_async_call", new_callable=AsyncMock), patch(
        "custom_components.versatile_thermostat.underlyings.async_call_later",
        return_value=cancel_resend,
    ) as mock_call_later:
        assert await under.set_hvac_mode(VThermHvacMode_HEAT)
        assert mock_call_later.call_count == 1
        assert under._cancel_set_temperature_later is cancel_resend

        assert await under.set_hvac_mode(VThermHvacMode_OFF)

    # the resend scheduled by HEAT is cancelled and no new one is scheduled for OFF
    cancel_resend.assert_called_once()
    assert mock_call_later.call_count == 1
    assert under._cancel_set_temperature_later is None


@pytest.mark.parametrize("mode", [VThermHvacMode_HEAT, VThermHvacMode_COOL])
async def test_repair_resends_conforming_temperature_and_restarts_grace(hass: HomeAssistant, mode):
    """Repair retains #1900 even with a matching setpoint and moves the next repair deadline."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=ThermostatOverClimate)
    thermostat.external_manager = ExternalManager(thermostat)
    thermostat.now = now
    thermostat.name = "thermostat"
    thermostat.is_ready = True
    thermostat.vtherm_hvac_mode = mode
    thermostat.get_underlying_hvac_mode.side_effect = lambda value: value
    thermostat.target_temperature = 20.0
    thermostat.regulated_target_temperature = 20.0
    thermostat.power_manager.check_power_available = AsyncMock(return_value=(True, None))
    under = UnderlyingClimate(hass, thermostat, "climate.test")
    under._is_initialized = True
    under._last_sent_temperature = 20.0
    attributes = {"supported_features": ClimateEntityFeature.TARGET_TEMPERATURE, "min_temp": 15, "max_temp": 30, "temperature": 20.0}
    under._state_manager.get_state = MagicMock(return_value=State(under.entity_id, HVACMode.OFF, attributes=attributes))
    thermostat.all_underlying_entities = [under]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    callbacks = []

    def schedule(_hass, delay, callback):
        assert delay == 2
        callbacks.append(callback)
        return MagicMock()

    with (
        patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later", side_effect=schedule),
        patch.object(under, "check_and_repair", new=AsyncMock(wraps=under.check_and_repair)) as check,
    ):
        original = under.last_command_sent_datetime
        assert await manager.check_and_repair() is True
        # the mode is not sent on its own: the delayed repair sends it, then the setpoint, one call after the other
        service.assert_not_awaited()
        assert under.last_command_sent_datetime == original
        assert len(callbacks) == 1
        thermostat.now = now + timedelta(seconds=2)
        await callbacks[0](None)
        assert under.last_command_sent_datetime == thermostat.now
        assert [args.args[1] for args in service.await_args_list] == [SERVICE_SET_HVAC_MODE, SERVICE_SET_TEMPERATURE]
        assert [args.args[3] for args in service.await_args_list] == [True, True]
        assert service.await_args_list[1].args[2]["temperature"] == 20.0
        # the device applies the mode sent by the repair
        under._state_manager.get_state.return_value = State(under.entity_id, str(mode), attributes=attributes)
        thermostat.now = now + timedelta(seconds=11.999)
        assert await manager.check_and_repair() is False
        assert check.await_count == 1
        thermostat.now = now + timedelta(seconds=12)
        assert await manager.check_and_repair() is False
        assert check.await_count == 2
        assert service.await_count == 2


async def test_matching_climate_mode_setpoint_difference_does_not_repair(hass: HomeAssistant):
    """A setpoint mismatch alone is not a climate repair."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=ThermostatOverClimate)
    thermostat.now = now
    thermostat.name = "thermostat"
    thermostat.is_ready = True
    thermostat.vtherm_hvac_mode = VThermHvacMode_HEAT
    thermostat.get_underlying_hvac_mode.side_effect = lambda value: value
    thermostat.target_temperature = 22
    under = UnderlyingClimate(hass, thermostat, "climate.test")
    under._is_initialized = True
    under._state_manager.get_state = MagicMock(return_value=State(under.entity_id, HVACMode.HEAT, attributes={"temperature": 18}))
    under._last_command_sent_datetime = now - timedelta(seconds=10)
    thermostat.all_underlying_entities = [under]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service:
        assert await manager.check_and_repair() is False
        service.assert_not_awaited()


@pytest.mark.parametrize("reason", ["blocked", "failed", "duplicate", "uninitialized"])
async def test_climate_non_send_preserves_timestamp(hass: HomeAssistant, reason):
    """Blocked, failed, deduplicated and uninitialized commands do not update the timestamp."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=ThermostatOverClimate)
    thermostat.now = now
    thermostat.get_underlying_hvac_mode.side_effect = lambda value: value
    under = UnderlyingClimate(hass, thermostat, "climate.test")
    under._is_initialized = reason != "uninitialized"
    under._state_manager.get_state = MagicMock(return_value=State(under.entity_id, HVACMode.HEAT))
    original = under.last_command_sent_datetime
    with (
        patch.object(under, "is_command_blocked", return_value=reason == "blocked"),
        patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock, side_effect=RuntimeError("failure") if reason == "failed" else None) as service,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later") as schedule,
    ):
        if reason == "duplicate":
            under._hvac_mode = VThermHvacMode_HEAT
            assert await under.set_hvac_mode(VThermHvacMode_HEAT) is False
        else:
            await under.set_humidity(40)
        assert under.last_command_sent_datetime == original
        assert service.await_count == int(reason == "failed")
        schedule.assert_not_called()


@pytest.mark.parametrize("mode", [VThermHvacMode_HEAT, VThermHvacMode_COOL])
async def test_repair_then_off_cancels_temperature_resend(hass: HomeAssistant, mode):
    """OFF cancels the callback scheduled by a repair without sending temperature."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=ThermostatOverClimate)
    thermostat.external_manager = ExternalManager(thermostat)
    thermostat.now = now
    thermostat.vtherm_hvac_mode = mode
    thermostat.get_underlying_hvac_mode.side_effect = lambda value: value
    thermostat.power_manager.check_power_available = AsyncMock(return_value=(True, None))
    under = UnderlyingClimate(hass, thermostat, "climate.test")
    under._is_initialized = True
    under._state_manager.get_state = MagicMock(return_value=State(under.entity_id, HVACMode.OFF))
    cancel = MagicMock()
    with (
        patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later", return_value=cancel) as schedule,
    ):
        assert await under.check_and_repair() is True
        thermostat.now = now + timedelta(seconds=1)
        assert await under.set_hvac_mode(VThermHvacMode_OFF) is True
        cancel.assert_called_once()
        assert schedule.call_count == 1
        assert under._cancel_set_temperature_later is None
        # the repaired heat/cool was only pending: OFF is the single command sent and it drops the pending mode
        assert [args.args[1] for args in service.await_args_list] == [SERVICE_SET_HVAC_MODE]
        assert service.await_args_list[0].args[2]["hvac_mode"] == HVACMode.OFF
        assert not under._mode_not_sent
        assert under.last_command_sent_datetime == thermostat.now


@pytest.mark.parametrize("age, immediate", [(0, False), (2, False), (2.001, True)])
async def test_fan_delay_and_timestamp_unchanged(hass: HomeAssistant, age, immediate):
    """Fan sends remain strictly more than two seconds apart and timestamp only sends."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=ThermostatOverClimate)
    thermostat.now = now
    under = UnderlyingClimate(hass, thermostat, "climate.test")
    under._is_initialized = True
    under._last_command_sent_datetime = now - timedelta(seconds=age)
    original = under.last_command_sent_datetime
    with (
        patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later") as schedule,
    ):
        await under.set_fan_mode("high")
        assert service.await_count == int(immediate)
        assert schedule.call_count == int(not immediate)
        assert under.last_command_sent_datetime == (now if immediate else original)
        if not immediate:
            assert schedule.call_args.args[1] == 2
            thermostat.now = original + timedelta(seconds=2)
            await schedule.call_args.args[2](None)
            assert service.await_count == 0
            assert schedule.call_count == 2
            thermostat.now += timedelta(milliseconds=1)
            await schedule.call_args.args[2](None)
            assert service.await_count == 1
            assert under.last_command_sent_datetime == thermostat.now


@pytest.mark.parametrize(
    "under_state, hvac_mode, hvac_action, target_temp, current_temp, expected_result, description",
    [
        # fmt: off
        #
        # With full state (hvac_mode and hvac_action)
        # Case 0: state.state == HVACMode.OFF
        (State("climate.entityid", HVACMode.OFF, attributes={ "hvac_action": HVACAction.OFF }), None, None, None, None, False, "hvac_mode OFF with hvac_action OFF"),

        # Case 1: state.state == HVACMode.HEAT and hvac_action == HVACAction.HEATING
        (State("climate.entityid", HVACMode.HEAT, attributes={ "hvac_action": HVACAction.HEATING }), None, None, None, None, True, "hvac_mode HEAT with hvac_action HEATING"),

        # Case 2: state.state == HVACMode.HEAT and hvac_action == HVACAction.IDLE
        (State("climate.entityid", HVACMode.HEAT, attributes={ "hvac_action": HVACAction.IDLE }), None, None, None, None, False, "hvac_mode HEAT with hvac_action IDLE"),

        # Case 3: state.state == HVACMode.HEAT and hvac_action == HVACAction.OFF
        (State("climate.entityid", HVACMode.HEAT, attributes={ "hvac_action": HVACAction.OFF }), None, None, None, None, False, "hvac_mode HEAT with hvac_action OFF"),

        # Case 4: state.state == HVACMode.COOL and hvac_action == HVACAction.COOLING
        (State("climate.entityid", HVACMode.COOL, attributes={ "hvac_action": HVACAction.COOLING }), None, None, None, None, True, "hvac_mode COOL with hvac_action COOLING"),

        # Case 5: state.state == HVACMode.COOL and hvac_action == HVACAction.IDLE
        (State("climate.entityid", HVACMode.COOL, attributes={ "hvac_action": HVACAction.IDLE }), None, None, None, None, False, "hvac_mode COOL with hvac_action IDLE"),

        # Case 6: state.state == HVACMode.COOL and hvac_action == HVACAction.OFF
        (State("climate.entityid", HVACMode.COOL, attributes={ "hvac_action": HVACAction.OFF }), None, None, None, None, False, "hvac_mode COOL with hvac_action OFF"),

        #
        # With hvac_mode but with no hvac_action
        # Case 7: state.state == HVACMode.OFF
        (State("climate.entityid", HVACMode.OFF, attributes={ }), None, HVACAction.OFF, None, None, False, "no hvac_action - hvac_mode OFF with hvac_action OFF"),

        # Case 8: state.state == HVACMode.HEAT and hvac_action == HVACAction.HEATING
        (State("climate.entityid", HVACMode.HEAT, attributes={ }), None, HVACAction.HEATING, None, None, True, "no hvac_action - hvac_mode HEAT with hvac_action HEATING"),

        # Case 9: state.state == HVACMode.HEAT and hvac_action == HVACAction.IDLE
        (State("climate.entityid", HVACMode.HEAT, attributes={ }), None, HVACAction.IDLE, None, None, False, "no hvac_action - hvac_mode HEAT with hvac_action IDLE"),

        # Case 10: state.state == HVACMode.HEAT and hvac_action == HVACAction.OFF
        (State("climate.entityid", HVACMode.HEAT, attributes={ }), None, HVACAction.OFF, None, None, False, "no hvac_action - hvac_mode HEAT with hvac_action OFF"),

        # Case 11: state.state == HVACMode.COOL and hvac_action == HVACAction.COOLING
        (State("climate.entityid", HVACMode.COOL, attributes={ }), None, HVACAction.COOLING, None, None, True, "no hvac_action - hvac_mode COOL with hvac_action COOLING"),

        # Case 12: state.state == HVACMode.COOL and hvac_action == HVACAction.IDLE
        (State("climate.entityid", HVACMode.COOL, attributes={ }), None, HVACAction.IDLE, None, None, False, "no hvac_action - hvac_mode COOL with hvac_action IDLE"),

        # Case 13: state.state == HVACMode.COOL and hvac_action == HVACAction.OFF
        (State("climate.entityid", HVACMode.COOL, attributes={ }), None, HVACAction.OFF, None, None, False, "no hvac_action - hvac_mode COOL with hvac_action OFF"),

        #
        # With hvac_mode but with no hvac_action and only temperature
        # Case 14: state.state == HVACMode.OFF
        (State("climate.entityid", HVACMode.OFF, attributes={ }), None, None, None, None, False, "no hvac_action - hvac_mode OFF with hvac_action OFF"),

        # Case 15: state.state == HVACMode.HEAT and hvac_action == HVACAction.HEATING
        (State("climate.entityid", HVACMode.HEAT, attributes={ }), None, None, 18, 17, True, "no hvac_action - hvac_mode HEAT with hvac_action HEATING"),

        # Case 16: state.state == HVACMode.HEAT and hvac_action == HVACAction.IDLE
        (State("climate.entityid", HVACMode.HEAT, attributes={ }), None, None, 18, 18, False, "no hvac_action - hvac_mode HEAT with hvac_action IDLE"),

        # Case 17: state.state == HVACMode.HEAT and hvac_action == HVACAction.OFF
        (State("climate.entityid", HVACMode.HEAT, attributes={ }), None, None, 18, 19, False, "no hvac_action - hvac_mode HEAT with hvac_action OFF"),

        # Case 18: state.state == HVACMode.COOL and hvac_action == HVACAction.COOLING
        (State("climate.entityid", HVACMode.COOL, attributes={ }), None, None, 17, 18, True, "no hvac_action - hvac_mode COOL with hvac_action COOLING"),

        # Case 19: state.state == HVACMode.COOL and hvac_action == HVACAction.IDLE
        (State("climate.entityid", HVACMode.COOL, attributes={ }), None, None, 17, 17, False, "no hvac_action - hvac_mode COOL with hvac_action IDLE"),

        # Case 20: state.state == HVACMode.COOL and hvac_action == HVACAction.OFF
        (State("climate.entityid", HVACMode.COOL, attributes={ }), None, None, 18, 17, False, "no hvac_action - hvac_mode COOL with hvac_action OFF"),
        # fmt: on
    ],
)
async def test_under_climate_is_device_active(
    hass: HomeAssistant,
    under_state,
    hvac_mode,
    hvac_action,
    target_temp,
    current_temp,
    expected_result,
    description,
):
    """Test UnderlyingClimate.is_device_active with different states and hvac configurations"""

    vtherm = await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=hvac_mode,
        hvac_action=hvac_action if hvac_action is not None else HVACAction.OFF,  # Default to OFF if None
    )

    # Set target and current temperatures
    vtherm.set_temperature(temperature=target_temp)
    vtherm.set_current_temperature(current_temp)

    under = UnderlyingClimate(hass, vtherm, vtherm.entity_id)

    under.state_manager.get_state = MagicMock(return_value=under_state)

    # Use patch.object to avoid permanently modifying the UnderlyingClimate class
    with patch.object(type(under), "is_initialized", new_callable=PropertyMock, return_value=True), \
         patch.object(type(under), "underlying_target_temperature", new_callable=PropertyMock, return_value=target_temp), \
         patch.object(type(under), "underlying_current_temperature", new_callable=PropertyMock, return_value=current_temp), \
         patch.object(type(under), "underlying_hvac_action", new_callable=PropertyMock, return_value=hvac_action):

        # Test the is_device_active property with the given configuration
        result = under.is_device_active

    assert result == expected_result, (
        f"{description}: Expected is_device_active={expected_result}, "
        f"but got {result}. "
        f"hvac_mode={hvac_mode}, hvac_action={hvac_action}, "
        f"state={under_state}, target_temp={target_temp}, current_temp={current_temp}"
    )


async def test_repeated_turn_off_preserves_last_mode(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
    fake_underlying_climate,
):
    """Test that repeated calls to async_turn_off do not overwrite _last_hvac_mode with OFF."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert entity is not None

    # Thermostat in HEAT mode
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await hass.async_block_till_done()
    assert entity.hvac_mode == VThermHvacMode_HEAT

    # 1. First call to async_turn_off() -> State is OFF
    await entity.async_turn_off()
    await hass.async_block_till_done()
    assert entity.hvac_mode == VThermHvacMode_OFF
    assert entity._last_hvac_mode == VThermHvacMode_HEAT

    # 2. Second call to async_turn_off() -> _last_hvac_mode remains HEAT (not overwritten by OFF)
    await entity.async_turn_off()
    await hass.async_block_till_done()
    assert entity.hvac_mode == VThermHvacMode_OFF
    assert entity._last_hvac_mode == VThermHvacMode_HEAT

    # 3. Call async_turn_on() -> Thermostat correctly switches back to HEAT
    await entity.async_turn_on()
    await hass.async_block_till_done()
    assert entity.hvac_mode == VThermHvacMode_HEAT

    entity.remove_thermostat()
