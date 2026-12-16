# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

""" Test the Security featrure """
from unittest.mock import patch, call, PropertyMock, MagicMock
from datetime import timedelta, datetime
import logging

from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)
from custom_components.versatile_thermostat.thermostat_switch import (
    ThermostatOverSwitch,
)
from custom_components.versatile_thermostat.feature_safety_manager import (
    FeatureSafetyManager,
)
from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

logging.getLogger().setLevel(logging.DEBUG)


async def test_safety_feature_manager_create(
    hass: HomeAssistant,
):
    """Test the FeatureMotionManager class direclty"""

    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")

    # 1. creation
    safety_manager = FeatureSafetyManager(fake_vtherm, hass)

    assert safety_manager is not None
    assert safety_manager.is_configured is False
    assert safety_manager.is_safety_detected is False
    assert safety_manager.safety_state is STATE_UNAVAILABLE
    assert safety_manager.name == "the name"

    assert len(safety_manager._active_listener) == 0

    custom_attributes = {}
    safety_manager.add_custom_attributes(custom_attributes)
    assert custom_attributes["is_safety_configured"] is False
    assert custom_attributes.get("safety_manager") is None


@pytest.mark.parametrize(
    "safety_delay_min, safety_min_on_percent, safety_default_on_percent, is_configured, state",
    [
        # fmt: off
        ( 10, 11, 12, True, STATE_UNKNOWN),
        ( None, 11, 12, False, STATE_UNAVAILABLE),
        ( 10, None, 12, True, STATE_UNKNOWN),
        ( 10, 11, None, True, STATE_UNKNOWN),
        ( 10, None, None, True, STATE_UNKNOWN),
        ( None, None, None, False, STATE_UNAVAILABLE),
        # fmt: on
    ],
)
async def test_safety_feature_manager_post_init(
    hass: HomeAssistant,
    safety_delay_min,
    safety_min_on_percent,
    safety_default_on_percent,
    is_configured,
    state,
):
    """Test the FeatureSafetyManager class direclty"""

    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")

    # 1. creation
    safety_manager = FeatureSafetyManager(fake_vtherm, hass)
    assert safety_manager is not None

    # 2. post_init
    safety_manager.post_init(
        {
            CONF_SAFETY_DELAY_MIN: safety_delay_min,
            CONF_SAFETY_MIN_ON_PERCENT: safety_min_on_percent,
            CONF_SAFETY_DEFAULT_ON_PERCENT: safety_default_on_percent,
        }
    )

    assert safety_manager.is_configured is is_configured
    assert safety_manager.safety_state is state

    custom_attributes = {}
    safety_manager.add_custom_attributes(custom_attributes)
    assert custom_attributes["is_safety_configured"] is is_configured

    if safety_manager.is_configured:
        expected_min_on_percent = (
            safety_min_on_percent
            if safety_min_on_percent is not None
            else DEFAULT_SAFETY_MIN_ON_PERCENT
        )
        expected_default_on_percent = (
            safety_default_on_percent
            if safety_default_on_percent is not None
            else DEFAULT_SAFETY_DEFAULT_ON_PERCENT
        )
        assert safety_manager.safety_min_on_percent == expected_min_on_percent
        assert safety_manager.safety_default_on_percent == expected_default_on_percent
        assert custom_attributes["safety_manager"]["safety_state"] is state
        assert custom_attributes["safety_manager"]["safety_delay_min"] == safety_delay_min
        assert custom_attributes["safety_manager"]["safety_min_on_percent"] == expected_min_on_percent
        assert custom_attributes["safety_manager"]["safety_default_on_percent"] == expected_default_on_percent


async def test_safety_manager_clears_proportional_override_when_requested_off(
    hass: HomeAssistant,
):
    """Clear the proportional safety override when OFF forces safety inactive."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.has_prop = True
    fake_vtherm.unset_safety = MagicMock()
    fake_vtherm.requested_state.hvac_mode = VThermHvacMode_OFF

    safety_manager = FeatureSafetyManager(fake_vtherm, hass)
    safety_manager.post_init(
        {
            CONF_SAFETY_DELAY_MIN: 10,
            CONF_SAFETY_MIN_ON_PERCENT: 0.5,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
        }
    )
    safety_manager._safety_state = STATE_ON

    await safety_manager.refresh_state()

    assert safety_manager.safety_state is STATE_OFF
    fake_vtherm.unset_safety.assert_called_once_with()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_service_set_safety_with_delay_only(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    fake_underlying_switch: MockSwitch,
):
    """Test that the optional safety service fields can be omitted."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        data=dict(FULL_SWITCH_CONFIG),
    )
    entity: ThermostatOverSwitch = await create_thermostat(hass, entry, "climate.theoverswitchmockname")

    previous_min_on_percent = entity.safety_manager.safety_min_on_percent
    previous_default_on_percent = entity.safety_manager.safety_default_on_percent

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_SAFETY,
        {"entity_id": entity.entity_id, "delay_min": 30},
        blocking=True,
    )

    assert entity.safety_manager.safety_delay_min == 30
    assert entity.safety_manager.safety_min_on_percent == previous_min_on_percent
    assert entity.safety_manager.safety_default_on_percent == previous_default_on_percent


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_security_feature(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    fake_underlying_switch: MockSwitch,
):
    """Test the security feature and https://github.com/jmcollin78/versatile_thermostat/issues/49:
    1. creates a thermostat and check that security is off
    2. activate security feature when date is expired
    3. change the preset to boost
    5. resolve the date issue
    6. check that security is off and preset is changed to boost
    """

    tz = get_tz(hass)  # pylint: disable=invalid-name

    temps = {
        "frost": 7,
        "eco": 17,
        "comfort": 18,
        "boost": 19,
    }

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        # With migration
        version=CONFIG_VERSION,
        minor_version=0,
        data={
            "name": "TheOverSwitchMockName",
            "thermostat_type": "thermostat_over_switch",
            "temperature_sensor_entity_id": "sensor.mock_temp_sensor",
            "external_temperature_sensor_entity_id": "sensor.mock_ext_temp_sensor",
            "cycle_min": 5,
            "temp_min": 15,
            "temp_max": 30,
            "use_window_feature": False,
            "use_motion_feature": False,
            "use_power_feature": False,
            "use_presence_feature": False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            "proportional_function": "tpi",
            "tpi_coef_int": 0.3,
            "tpi_coef_ext": 0.01,
            "minimal_activation_delay": 30,
            "minimal_deactivation_delay": 0,
            "security_delay_min": 5,  # 5 minutes
            "security_min_on_percent": 0.2,
            "security_default_on_percent": 0.1,
        },
    )

    # 1. creates a thermostat and check that security is off
    now: datetime = datetime.now(tz=tz)
    entity: ThermostatOverSwitch = await create_thermostat(
        hass, entry, "climate.theoverswitchmockname"
    )
    assert entity

    await set_all_climate_preset_temp(hass, entity, temps, "theoverswitchmockname")

    assert entity.safety_manager.safety_state is not STATE_ON
    assert entity.safety_manager.is_safety_detected is False
    assert entity.preset_mode is not VThermPreset.SAFETY
    assert entity.preset_modes == [
        VThermPreset.NONE,
        VThermPreset.FROST,
        VThermPreset.ECO,
        VThermPreset.COMFORT,
        VThermPreset.BOOST,
    ]
    assert entity._last_ext_temperature_measure is not None
    assert entity._last_temperature_measure is not None
    assert (entity._last_temperature_measure.astimezone(tz) - now).total_seconds() < 1
    assert (
        entity._last_ext_temperature_measure.astimezone(tz) - now
    ).total_seconds() < 1

    # set a preset
    assert entity.preset_mode is VThermPreset.NONE
    await entity.async_set_preset_mode(VThermPreset.COMFORT)
    assert entity.preset_mode == VThermPreset.COMFORT

    # Turn On the thermostat
    assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT

    # 2. activate security feature when date is expired
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
    ) as mock_heater_on:
        event_timestamp = now - timedelta(minutes=6)

        # set temperature to 15 so that on_percent will be > security_min_on_percent (0.2)
        await send_temperature_change_event(entity, 15, event_timestamp)
        await wait_for_local_condition(lambda: entity.safety_state is STATE_ON)

        assert entity.safety_state is STATE_ON
        assert entity.preset_mode == VThermPreset.SAFETY
        assert entity.requested_state.preset == VThermPreset.COMFORT
        # assert entity._saved_preset_mode == VThermPreset.COMFORT
        assert entity.on_percent == 0.1
        assert entity._prop_algorithm.calculated_on_percent == 0.9

        assert mock_send_event.call_count == 3
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.SAFETY}),
                call.send_event(
                    EventType.TEMPERATURE_EVENT,
                    {
                        "last_temperature_measure": event_timestamp.isoformat(),
                        "last_ext_temperature_measure": entity._last_ext_temperature_measure.isoformat(),
                        "current_temp": 15,
                        "current_ext_temp": None,
                        "target_temp": 18,
                    },
                ),
                call.send_event(
                    EventType.SAFETY_EVENT,
                    {
                        "type": "start",
                        "last_temperature_measure": event_timestamp.isoformat(),
                        "last_ext_temperature_measure": entity._last_ext_temperature_measure.isoformat(),
                        "current_temp": 15,
                        "current_ext_temp": None,
                        "target_temp": 18,
                    },
                ),
            ],
            any_order=True,
        )

        # The safety start commands the heater once at the default on-percent
        mock_heater_on.assert_called_once_with()

    # 3. Change the preset to Boost (we should stay in SAFETY)
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
    ) as mock_heater_on:
        await entity.async_set_preset_mode(VThermPreset.BOOST)

        # 4. check that security is still on
        assert entity.safety_manager.safety_state is STATE_ON
        assert entity.safety_manager.is_safety_detected is True
        assert entity.on_percent == 0.1
        assert entity._prop_algorithm.calculated_on_percent == 1
        # assert entity._saved_preset_mode == VThermPreset.BOOST
        assert entity.preset_mode is VThermPreset.SAFETY
        assert entity.requested_state.preset == VThermPreset.BOOST
        assert entity.target_temperature == 19  # Boost

    # 5. resolve the datetime issue
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
    ) as mock_heater_on:
        event_timestamp = datetime.now()

        # set temperature to 15 so that on_percent will be > security_min_on_percent (0.2)
        await send_temperature_change_event(entity, 15.2, event_timestamp)

        await wait_for_local_condition(lambda: entity.safety_manager.safety_state is not STATE_ON)

        assert entity.safety_manager.safety_state is not STATE_ON
        assert entity.safety_manager.is_safety_detected is False

        assert entity.preset_mode == VThermPreset.BOOST
        assert entity.requested_state.preset == VThermPreset.BOOST
        assert entity.target_temperature == 19  # Boost
        assert entity.on_percent == 1.0
        assert entity._prop_algorithm.calculated_on_percent == 1.0

        assert mock_send_event.call_count == 2
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.BOOST}),
                call.send_event(
                    EventType.SAFETY_EVENT,
                    {
                        "type": "end",
                        "last_temperature_measure": event_timestamp.astimezone(tz).isoformat(),
                        "last_ext_temperature_measure": entity._last_ext_temperature_measure.astimezone(tz).isoformat(),
                        "current_temp": 15.2,
                        "current_ext_temp": None,
                        "target_temp": 19,  # Boost
                    },
                ),
            ],
            any_order=True,
        )

        # The end of the safety mode commands the heater once for the new preset
        mock_heater_on.assert_called_once_with()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_security_feature_back_on_percent(hass: HomeAssistant, skip_hass_states_is_state, fake_underlying_switch: MockSwitch):
    """Test the security feature and https://github.com/jmcollin78/versatile_thermostat/issues/49:
    1. creates a thermostat and check that security is off, preset Boost
    2. change temperature so that on_percent is high
    3. send next timestamp date so that security is on WITH A Eco preset that makes a on_percent low
    4. this shoud resolve the date issue
    4. check that security is off and preset is Boost
    """

    tz = get_tz(hass)  # pylint: disable=invalid-name
    temps = {
        "eco": 17,
        "comfort": 18.9,
        "boost": 19,
        "frost": 10,
    }

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        data={
            "name": "TheOverSwitchMockName",
            "thermostat_type": "thermostat_over_switch",
            "temperature_sensor_entity_id": "sensor.mock_temp_sensor",
            "external_temperature_sensor_entity_id": "sensor.mock_ext_temp_sensor",
            "cycle_min": 5,
            "temp_min": 15,
            "temp_max": 30,
            "use_window_feature": False,
            "use_motion_feature": False,
            "use_power_feature": False,
            "use_presence_feature": False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            "proportional_function": "tpi",
            "tpi_coef_int": 0.3,
            "tpi_coef_ext": 0.01,
            "minimal_activation_delay": 30,
            "minimal_deactivation_delay": 0,
            "safety_delay_min": 5,  # 5 minutes
            "safety_min_on_percent": 0.2,
            "safety_default_on_percent": 0.1,
        },
    )

    # 1. creates a thermostat and check that security is off
    now: datetime = datetime.now(tz=tz)
    entity: ThermostatOverSwitch = await create_thermostat(
        hass, entry, "climate.theoverswitchmockname"
    )
    assert entity

    await set_all_climate_preset_temp(hass, entity, temps, "theoverswitchmockname")

    assert entity.safety_manager.safety_state is not STATE_ON
    assert entity.safety_manager.is_safety_detected is False

    assert entity.preset_mode is not VThermPreset.SAFETY
    assert entity._last_ext_temperature_measure is not None
    assert entity._last_temperature_measure is not None
    assert (entity._last_temperature_measure.astimezone(tz) - now).total_seconds() < 1
    assert (
        entity._last_ext_temperature_measure.astimezone(tz) - now
    ).total_seconds() < 1

    # set a preset
    assert entity.preset_mode is VThermPreset.NONE
    await entity.async_set_preset_mode(VThermPreset.BOOST)
    assert entity.preset_mode == VThermPreset.BOOST

    # Turn On the thermostat
    assert entity.hvac_mode == VThermHvacMode_OFF
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    assert entity.hvac_mode == VThermHvacMode_HEAT

    # 2. activate on_percent
    await entity.cycle_scheduler.cancel_cycle()
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
    ) as mock_heater_on:
        event_timestamp = now + timedelta(minutes=1)
        entity._set_now(event_timestamp)  # pylint: disable=protected-access

        # set temperature to 17 so that on_percent will be > security_min_on_percent (0.2)
        await send_temperature_change_event(entity, 17, event_timestamp)
        assert entity._prop_algorithm.calculated_on_percent == 0.6
        assert entity.preset_mode == VThermPreset.BOOST
        assert entity.safety_state is not STATE_ON
        assert mock_send_event.call_count == 0

        # The cycle was cancelled before the temperature change so the scheduler
        # starts from a fresh cycle and commands the heater once
        mock_heater_on.assert_called_once_with()

    # 3. Set safety mode with a preset change
    await entity.cycle_scheduler.cancel_cycle()
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
    ) as mock_heater_on:
        # 6 min between two mesure
        event_timestamp = event_timestamp + timedelta(minutes=6)
        entity._set_now(event_timestamp)  # pylint: disable=protected-access

        await send_temperature_change_event(entity, 17, event_timestamp)

        assert entity._prop_algorithm.calculated_on_percent == 0.6

        assert entity.safety_state is STATE_ON
        assert entity.preset_mode == VThermPreset.SAFETY
        # assert entity._saved_preset_mode == VThermPreset.BOOST

        assert mock_send_event.call_count == 3
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.SAFETY}),
                call.send_event(
                    EventType.TEMPERATURE_EVENT,
                    {
                        "last_temperature_measure": event_timestamp.isoformat(),
                        "last_ext_temperature_measure": entity._last_ext_temperature_measure.isoformat(),
                        "current_temp": 17,
                        "current_ext_temp": None,
                        "target_temp": 19,
                    },
                ),
                call.send_event(
                    EventType.SAFETY_EVENT,
                    {
                        "type": "start",
                        "last_temperature_measure": event_timestamp.isoformat(),
                        "last_ext_temperature_measure": entity._last_ext_temperature_measure.isoformat(),
                        "current_temp": 17,
                        "current_ext_temp": None,
                        "target_temp": 19,
                    },
                ),
            ],
            any_order=True,
        )

        # The safety start cancels the running cycle and commands the heater once
        mock_heater_on.assert_called_once_with()

    # 4. change preset so that on_percent will be low
    event_timestamp = event_timestamp + timedelta(minutes=1)
    entity._set_now(event_timestamp)  # pylint: disable=protected-access

    # try to change the preset but still stay in safety so that when the safety will be off this temp mode will be restored
    await entity.async_set_preset_mode(VThermPreset.COMFORT)
    assert entity.safety_state is STATE_ON
    assert entity.preset_mode == VThermPreset.SAFETY

    # 5. resolve the datetime issue
    with patch(
        "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
    ) as mock_send_event, patch(
        "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
    ) as mock_heater_on:
        # +2 min between two mesure
        event_timestamp = event_timestamp + timedelta(minutes=2)
        entity._set_now(event_timestamp)  # pylint: disable=protected-access

        # set temperature to 18.9 so that on_percent will be > security_min_on_percent (0.2)
        await send_temperature_change_event(entity, 18.92, event_timestamp)

        assert entity.safety_manager.safety_state is not STATE_ON
        assert entity.safety_manager.is_safety_detected is False

        assert entity.preset_mode == VThermPreset.COMFORT
        # assert entity._saved_preset_mode == VThermPreset.ECO
        assert entity.on_percent == 0.0
        assert entity._prop_algorithm.calculated_on_percent == 0.0

        assert mock_send_event.call_count == 2
        mock_send_event.assert_has_calls(
            [
                call.send_event(EventType.PRESET_EVENT, {"preset": VThermPreset.COMFORT}),
                call.send_event(
                    EventType.SAFETY_EVENT,
                    {
                        "type": "end",
                        "last_temperature_measure": event_timestamp.astimezone(tz).isoformat(),
                        "last_ext_temperature_measure": entity._last_ext_temperature_measure.astimezone(tz).isoformat(),
                        "current_temp": 18.92,
                        "current_ext_temp": None,
                        "target_temp": 18.9,  # comfort
                    },
                ),
            ],
            any_order=True,
        )

        # Heater is stays off
        assert mock_heater_on.call_count == 0


async def test_security_over_climate(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Test that when a underlying climate is not available the VTherm doesn't go into safety mode"""

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_CONFIG,  # 5 minutes security delay
    )

    # fake_underlying_climate = MockClimate(hass, "mockUniqueId", "MockClimateName", {}, VThermHvacMode_HEAT, HVACAction.HEATING)
    fake_underlying_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, VThermHvacMode_HEAT, HVACAction.HEATING)

    with patch("custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event") as mock_send_event:

        entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert entity

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True

        await wait_for_local_condition(lambda: entity.is_ready)

        # Even if the underlying is HEATING it will be off at startup
        await wait_for_local_condition(
            lambda: entity.vtherm_hvac_mode is VThermHvacMode_OFF
            and entity.hvac_action is HVACAction.OFF
        )
        assert entity.hvac_action is HVACAction.OFF
        assert fake_underlying_climate.hvac_mode == HVACMode.OFF
        assert fake_underlying_climate.hvac_action == HVACAction.OFF

        assert entity.target_temperature == entity.min_temp
        assert entity.preset_modes == [
            VThermPreset.NONE,
            VThermPreset.FROST,
            VThermPreset.ECO,
            VThermPreset.COMFORT,
            VThermPreset.BOOST,
        ]
        assert entity.preset_mode is VThermPreset.NONE
        assert entity.safety_manager.safety_state is not STATE_ON
        assert entity.safety_manager.is_safety_detected is False

        # should have been called with EventType.PRESET_EVENT and EventType.HVAC_MODE_EVENT
        assert mock_send_event.call_count == 2
        mock_send_event.assert_has_calls(
            [
                # At startup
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
        assert entity._last_temperature_measure.astimezone(tz) >= now
        assert entity._last_ext_temperature_measure.astimezone(tz) >= now

        # Tries to turns on the Thermostat
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.hvac_mode == VThermHvacMode_HEAT

        # One call more
        assert mock_send_event.call_count == 3
        mock_send_event.assert_has_calls(
            [
                call.send_event(
                    EventType.HVAC_MODE_EVENT,
                    {"hvac_mode": VThermHvacMode_HEAT},
                ),
            ]
        )

        # 2. activate security feature when date is expired
        with patch(
            "custom_components.versatile_thermostat.base_thermostat.BaseThermostat.send_event"
        ) as mock_send_event, patch(
            "custom_components.versatile_thermostat.underlyings.UnderlyingSwitch.turn_on"
        ):
            event_timestamp = now - timedelta(minutes=6)

            await send_temperature_change_event(entity, 15, event_timestamp)
            # Should stay False because a climate is never in safety mode
            assert entity.safety_state is not STATE_ON
            assert entity.preset_mode == "none"
            # assert entity._saved_preset_mode == "none"

    entity.remove_thermostat()
