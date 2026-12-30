# pylint: disable=missing-function-docstring, missing-module-docstring, protected-access

from unittest.mock import AsyncMock, MagicMock, call, patch

import pytest

from vtherm_api import ValveCommandCause

from homeassistant.const import STATE_ON, STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import State

from custom_components.versatile_thermostat.underlyings import UnderlyingSwitch, UnderlyingClimate, UnderlyingValve, UnderlyingValveRegulation
from custom_components.versatile_thermostat.vtherm_hvac_mode import VThermHvacMode_OFF, VThermHvacMode_HEAT, VThermHvacMode_FAN_ONLY, VThermHvacMode_COOL, VThermHvacMode_AUTO


def _make_valve_regulation_thermostat():
    """Build the minimum thermostat contract used by bootstrap tests."""
    thermostat = MagicMock()
    thermostat.valve_open_percent = None
    thermostat.now = None
    thermostat.is_sleeping = False
    thermostat.vtherm_hvac_mode = VThermHvacMode_OFF
    thermostat.is_initialized = False
    thermostat.init_underlyings_completed = AsyncMock()
    return thermostat


@pytest.mark.asyncio
async def test_valve_regulation_bootstraps_unknown_degrees_without_feedback(hass):
    """An unknown degree gets one d=0 seed but remains uninitialized."""
    thermostat = _make_valve_regulation_thermostat()
    climate = MagicMock()
    hass.states.async_set("number.opening", STATE_UNKNOWN, {"min": 0, "max": 100})
    hass.states.async_set("number.closing", "80", {"min": 0, "max": 100})

    valve = UnderlyingValveRegulation(
        hass,
        thermostat,
        "number.opening",
        "number.closing",
        climate,
        min_opening_degree=0,
        max_opening_degree=100,
        max_closing_degree=100,
    )
    valve.check_initial_state = AsyncMock()
    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as async_call:
        await valve.async_startup()
        await hass.async_block_till_done()

        assert valve.is_initialized is False
        assert valve.state_manager.is_all_states_initialized is False
        assert valve.bootstrap_diagnostics["seed_targets"] == {"number.opening": "seed_attempted"}
        assert valve.bootstrap_diagnostics["seed_attempted_targets"] == ["number.opening"]
        assert async_call.await_count == 1
        assert async_call.await_args.args[5]["entity_id"] == "number.opening"
        assert async_call.await_args.args[2]["value"] == 0
        await valve._seed_unknown_degrees_once()
        assert async_call.await_count == 1

        hass.states.async_set("number.opening", "0", {"min": 0, "max": 100})
        await hass.async_block_till_done()
        assert valve.is_initialized is True
        valve.check_initial_state.assert_awaited_once()
    valve.remove_entity()


@pytest.mark.asyncio
async def test_valve_regulation_bootstrap_rejection_remains_uninitialized(hass):
    """A helper error consumes the one-shot attempt without false readiness."""
    thermostat = _make_valve_regulation_thermostat()
    hass.states.async_set("number.opening", STATE_UNKNOWN, {"min": 0, "max": 100})

    valve = UnderlyingValveRegulation(
        hass,
        thermostat,
        "number.opening",
        None,
        MagicMock(),
        min_opening_degree=0,
        max_opening_degree=100,
        max_closing_degree=100,
    )
    valve.send_value_to_number = AsyncMock(side_effect=RuntimeError("rejected"))
    await valve.async_startup()
    await hass.async_block_till_done()

    assert valve.is_initialized is False
    assert valve.bootstrap_diagnostics["seed_targets"] == {"number.opening": "service_error"}
    valve.send_value_to_number.assert_awaited_once_with("number.opening", 0)
    await valve._seed_unknown_degrees_once()
    valve.send_value_to_number.assert_awaited_once()
    valve.remove_entity()


@pytest.mark.asyncio
async def test_valve_regulation_bootstrap_invalid_bounds_do_not_write(hass):
    """Missing or inconsistent bounds are diagnosed before any service call."""
    thermostat = _make_valve_regulation_thermostat()
    hass.states.async_set("number.opening", STATE_UNKNOWN, {"min": 100, "max": 0})

    valve = UnderlyingValveRegulation(
        hass,
        thermostat,
        "number.opening",
        None,
        MagicMock(),
        min_opening_degree=0,
        max_opening_degree=100,
        max_closing_degree=100,
    )
    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as async_call:
        await valve.async_startup()
        await hass.async_block_till_done()

        assert valve.is_initialized is False
        assert valve.bootstrap_diagnostics["seed_targets"] == {"number.opening": "invalid_bounds"}
        async_call.assert_not_awaited()
    valve.remove_entity()


@pytest.mark.asyncio
async def test_valve_regulation_unavailable_target_blocks_the_entire_pair(hass):
    """An unavailable target forbids writing even the other unknown target."""
    thermostat = _make_valve_regulation_thermostat()
    hass.states.async_set("number.opening", STATE_UNKNOWN, {"min": 0, "max": 100})
    hass.states.async_set("number.closing", STATE_UNAVAILABLE, {"min": 0, "max": 100})
    valve = UnderlyingValveRegulation(
        hass,
        thermostat,
        "number.opening",
        "number.closing",
        MagicMock(),
        min_opening_degree=0,
        max_opening_degree=100,
        max_closing_degree=100,
    )

    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as async_call:
        await valve.async_startup()
        await hass.async_block_till_done()

        assert valve.is_initialized is False
        assert valve.bootstrap_diagnostics["seed_targets"] == {"number.closing": "state_unavailable"}
        async_call.assert_not_awaited()
    valve.remove_entity()


@pytest.mark.asyncio
async def test_valve_regulation_numeric_degrees_keep_normal_initialization_flow(hass):
    """Numeric degrees preserve the existing initialization and parent notification flow."""
    thermostat = _make_valve_regulation_thermostat()
    thermostat.is_initialized = True
    hass.states.async_set("number.opening", "20", {"min": 0, "max": 100})
    hass.states.async_set("number.closing", "80", {"min": 0, "max": 100})

    valve = UnderlyingValveRegulation(
        hass,
        thermostat,
        "number.opening",
        "number.closing",
        MagicMock(),
        min_opening_degree=0,
        max_opening_degree=100,
        max_closing_degree=100,
    )
    valve.check_initial_state = AsyncMock()
    with patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as async_call:
        await valve.async_startup()
        await hass.async_block_till_done()

        assert valve.is_initialized is True
        assert valve.state_manager.is_all_states_initialized is True
        assert valve.bootstrap_diagnostics["seed_targets"] == {
            "number.opening": "already_numeric",
            "number.closing": "already_numeric",
        }
        async_call.assert_not_awaited()
        valve.check_initial_state.assert_awaited_once()
        thermostat.init_underlyings_completed.assert_awaited_once_with("number.opening")
    valve.remove_entity()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "hvac_mode, last_state, expect_off_call",
    [
        (VThermHvacMode_OFF, STATE_ON, True),
        (VThermHvacMode_OFF, STATE_OFF, False),
        (VThermHvacMode_HEAT, STATE_OFF, False),
        (VThermHvacMode_HEAT, STATE_ON, False),
        (VThermHvacMode_OFF, None, False),
        (VThermHvacMode_FAN_ONLY, STATE_UNAVAILABLE, False),
        (VThermHvacMode_OFF, STATE_UNKNOWN, False),
    ],
)
async def test_check_initial_state_underlying_switch(hass, request, hvac_mode, last_state, expect_off_call):
    """Test check_initial_state behavior for UnderlyingSwitch.

    - when thermostat HVAC mode is OFF and underlying is ON, the switch should be turned off
    - when HVAC mode is HEAT and underlying is OFF, no immediate turn_on is invoked but hvac_mode should be set
    """

    # Mock hass with async services call
    hass.services = MagicMock()
    hass.services.async_call = AsyncMock()

    # Minimal thermostat mock
    thermostat = MagicMock()
    thermostat.vtherm_hvac_mode = hvac_mode
    thermostat.now = None
    thermostat.is_inversed = False
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()
    # power_manager used by turn_on/turn_off - provide safe mocks
    power_manager = MagicMock()
    power_manager.add_power_consumption_to_central_power_manager = MagicMock()
    power_manager.sub_power_consumption_to_central_power_manager = MagicMock()
    power_manager.check_power_available = AsyncMock(return_value=(True, None))
    thermostat.power_manager = power_manager

    # Instantiate the UnderlyingSwitch
    u = UnderlyingSwitch(hass=hass, thermostat=thermostat, switch_entity_id="switch.test", keep_alive_sec=0.1)
    request.addfinalizer(u.remove_entity)
    assert u._is_on_part_running is None

    # Replace the command entry points with mocks to assert which one is invoked
    u.turn_off = AsyncMock()
    u.turn_on = AsyncMock()

    # Ensure no previous state
    assert u._last_known_underlying_state is None
    assert u.state_manager.is_all_states_initialized is True

    u.startup()
    # because hass is a MagicMock, the switch.test will have an initial state
    assert u.state_manager.is_all_states_initialized is False

    # Generate an fake new state event
    if last_state is not None:
        hass.states.async_set("switch.test", last_state)
        await hass.async_block_till_done()

    state_is_defined = last_state not in [None, STATE_UNAVAILABLE, STATE_UNKNOWN]
    if state_is_defined:
        # Now the state manager should be initialized
        assert u.state_manager.is_all_states_initialized is True
    else:
        # still not initialized
        assert u.state_manager.is_all_states_initialized is False

    # The switch underlying is never turned on by the initial state check, whatever
    # the configured state and mode combination.
    u.turn_on.assert_not_awaited()

    if last_state is None:
        # no state provided -> no initial check should be done
        assert u._last_known_underlying_state is None
        u.turn_off.assert_not_awaited()
        assert u._is_on_part_running is None
    else:
        # state provided -> check_initial_state should try to set HVAC mode
        assert u._last_known_underlying_state is not None
        # verify the stored state matches the passed state
        assert u._last_known_underlying_state.state == last_state
        if expect_off_call:
            u.turn_off.assert_awaited_once()
        else:
            u.turn_off.assert_not_awaited()
        expected_logical_state = True if last_state == STATE_ON else False if last_state == STATE_OFF else None
        assert u._is_on_part_running is expected_logical_state


@pytest.mark.asyncio
async def test_switch_check_and_repair_waits_for_first_observation(hass):
    """Repair must not infer OFF from an unset expectation."""
    thermostat = MagicMock()
    thermostat.is_inversed = False
    underlying = UnderlyingSwitch(hass, thermostat, "switch.unknown", 0)
    underlying._is_initialized = True
    underlying._state_manager.get_state = MagicMock(return_value=State("switch.unknown", STATE_ON))
    underlying.turn_on = AsyncMock()
    underlying.turn_off = AsyncMock()

    assert underlying._is_on_part_running is None
    assert await underlying.check_and_repair() is False
    underlying.turn_on.assert_not_awaited()
    underlying.turn_off.assert_not_awaited()
    underlying.remove_entity()


@pytest.mark.asyncio
@pytest.mark.parametrize("expected_state", [None, True, False])
async def test_switch_inhibition_resync_preserves_unknown_state(hass, expected_state):
    """An unknown observation must not change the cached expected switch state."""
    thermostat = MagicMock()
    thermostat.is_inversed = False
    underlying = UnderlyingSwitch(hass, thermostat, "switch.unknown", 0)
    underlying._is_initialized = True
    underlying._is_on_part_running = expected_state
    underlying._state_manager.get_state = MagicMock(return_value=None)
    underlying.on_inhibition_gate_opened = MagicMock()

    await underlying.async_inhibition_resync()

    assert underlying._is_on_part_running is expected_state
    underlying.on_inhibition_gate_opened.assert_called_once()
    underlying.remove_entity()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "hvac_mode, percent_open, last_state, min_open, max_open, expected_percent_open",
    [
        # an open valve is closed to the minimum opening when the thermostat is off
        (VThermHvacMode_OFF, 0, "50", 0, 100, 0),
        (VThermHvacMode_OFF, None, "50", 20, 100, 20),
        # a closed valve stays closed
        (VThermHvacMode_OFF, 5, "0", 10, 100, None),
        # a closed valve is opened when the thermostat asks for heat
        (VThermHvacMode_HEAT, 50, "0", 10, 100, 50),
        # A late valve report already matches the calculated demand.
        (VThermHvacMode_HEAT, None, "35", 0, 100, None),
        # a demand below the underlying minimum opening does not open the valve
        (VThermHvacMode_HEAT, 15, "0", 20, 100, None),
        # an unknown valve state is never driven
        (VThermHvacMode_OFF, None, None, 0, 100, None),
        (VThermHvacMode_HEAT, 10, STATE_UNAVAILABLE, 0, 100, None),
        (VThermHvacMode_AUTO, 20, STATE_UNKNOWN, 0, 100, None),
    ],
)
async def test_check_initial_state_underlying_valve(hass, hvac_mode, percent_open, last_state, min_open, max_open, expected_percent_open):
    """Test check_initial_state behavior for UnderlyingValve.

    Only a mismatch between the expected and the observed valve activity produces a
    command, and the command carries the opening derived from the thermostat demand.
    """

    hass.services = MagicMock()
    hass.services.async_call = AsyncMock()

    thermostat = MagicMock()
    thermostat.hvac_mode = hvac_mode
    thermostat.vtherm_hvac_mode = hvac_mode
    thermostat.valve_open_percent = 35 if hvac_mode == VThermHvacMode_HEAT else 0
    thermostat.valve_demand_percent = thermostat.valve_open_percent
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()
    thermostat.now = None

    u = UnderlyingValve(hass=hass, thermostat=thermostat, valve_entity_id="number.valve")
    # Mock send_percent_open and set_hvac_mode
    u.send_percent_open = AsyncMock()

    # Ensure initial percent is None
    assert u._percent_open is None
    u._percent_open = percent_open

    # Generate an fake new state event
    if last_state is not None:
        hass.states.async_set("number.valve", last_state, attributes={ "min": min_open, "max": max_open })
        await hass.async_block_till_done()

    # startup after init this time
    u.startup()
    state_is_defined = last_state not in [None, STATE_UNAVAILABLE, STATE_UNKNOWN]
    if state_is_defined:
        # Now the state manager should be initialized
        assert u.state_manager.is_all_states_initialized is True
    else:
        # still not initialized
        assert u.state_manager.is_all_states_initialized is False

    if expected_percent_open is None:
        u.send_percent_open.assert_not_awaited()
    else:
        u.send_percent_open.assert_awaited_once()
        assert u.send_percent_open.await_args.kwargs == {"cause": ValveCommandCause.STARTUP}
        assert u.percent_open == expected_percent_open

    if last_state is None:
        assert u._last_known_underlying_state is None
    else:
        assert u._last_known_underlying_state.state == last_state


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("opening", "threshold", "demand", "expected"),
    [
        pytest.param(100, 3, 100, 100, id="unchanged"),
        pytest.param(2, 3, 0, 0, id="first-zero-below-threshold"),
        pytest.param(50, 3, 50, 48, id="map-demand-once"),
        pytest.param(60, 0, 0, 0, id="plain-valve"),
    ],
)
async def test_open_valve_waits_for_initial_demand(hass, opening, threshold, demand, expected):
    """Use the observed opening as the baseline until the first real command."""
    thermostat = MagicMock(is_initialized=False, vtherm_hvac_mode=VThermHvacMode_HEAT, valve_demand_percent=None, valve_open_percent=0)
    valve = UnderlyingValve(
        hass,
        thermostat,
        "number.valve",
        min_opening_degree=0 if threshold else None,
        max_opening_degree=100 if threshold else None,
        opening_threshold=threshold,
        has_valve_control=threshold > 0,
    )
    valve.send_value_to_number = AsyncMock()
    hass.states.async_set(valve.entity_id, str(opening), {"min": 0, "max": 100})
    valve.startup()
    await hass.async_block_till_done()

    valve.send_value_to_number.assert_not_awaited()
    assert valve.percent_open == opening

    thermostat.valve_demand_percent = thermostat.valve_open_percent = demand
    await valve.set_valve_open_percent()
    assert valve.percent_open == expected
    await valve.set_valve_open_percent()

    if expected == opening:
        valve.send_value_to_number.assert_not_awaited()
    else:
        valve.send_value_to_number.assert_awaited_once_with(valve.entity_id, expected)
    valve.remove_entity()


@pytest.mark.asyncio
async def test_underlying_valve_activity_uses_raw_demand_and_physical_floor(hass):
    """Keep raw TPI activity separate from the physical valve floor."""
    thermostat = MagicMock()
    thermostat.valve_demand_percent = thermostat.valve_open_percent = 100
    thermostat.now = None
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()

    valve = UnderlyingValve(
        hass=hass,
        thermostat=thermostat,
        valve_entity_id="number.valve",
        min_opening_degree=10,
        max_opening_degree=50,
        max_closing_degree=60,
        opening_threshold=60,
        has_valve_control=True,
    )
    valve.send_percent_open = AsyncMock()
    hass.states.async_set("number.valve", "50", attributes={"min": 0, "max": 100})
    await hass.async_block_till_done()
    valve.startup()
    await hass.async_block_till_done()

    await valve.set_valve_open_percent()
    assert valve.should_device_be_active is True
    assert valve.is_device_active is True

    thermostat.valve_open_percent = 0
    hass.states.async_set("number.valve", "40", attributes={"min": 0, "max": 100})
    await hass.async_block_till_done()
    await valve.set_valve_open_percent()
    assert valve.should_device_be_active is False
    assert valve.is_device_active is False


@pytest.mark.asyncio
async def test_underlying_valve_is_active_at_opening_threshold(hass):
    """Treat a raw demand equal to the opening threshold as active."""
    thermostat = MagicMock()
    thermostat.valve_demand_percent = thermostat.valve_open_percent = 30
    thermostat.now = None
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()

    valve = UnderlyingValve(
        hass=hass,
        thermostat=thermostat,
        valve_entity_id="number.valve",
        min_opening_degree=10,
        max_opening_degree=100,
        max_closing_degree=60,
        opening_threshold=30,
        has_valve_control=True,
    )
    valve.send_percent_open = AsyncMock()
    hass.states.async_set("number.valve", "40", attributes={"min": 0, "max": 100})
    await hass.async_block_till_done()
    valve.startup()
    await hass.async_block_till_done()

    await valve.set_valve_open_percent()

    assert valve._raw_percent_open == 30
    assert valve.should_device_be_active is True


@pytest.mark.asyncio
async def test_underlying_valve_turn_off_resets_raw_demand(hass):
    """Reset both cached demands when turning a controlled valve off."""
    thermostat = MagicMock()
    thermostat.valve_demand_percent = thermostat.valve_open_percent = 100
    thermostat.now = None
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()

    valve = UnderlyingValve(
        hass=hass,
        thermostat=thermostat,
        valve_entity_id="number.valve",
        min_opening_degree=10,
        max_opening_degree=100,
        max_closing_degree=60,
        opening_threshold=30,
        has_valve_control=True,
    )
    valve.send_percent_open = AsyncMock()
    hass.states.async_set("number.valve", "50", attributes={"min": 0, "max": 100})
    await hass.async_block_till_done()
    valve.startup()
    await hass.async_block_till_done()

    valve.send_percent_open.assert_not_awaited()
    await valve.set_valve_open_percent()
    assert valve.percent_open == 100
    await valve.turn_off()

    assert valve._raw_percent_open == 0
    assert valve.percent_open == 40
    assert valve.should_device_be_active is False
    assert valve.send_percent_open.await_args_list == [call(), call(cause=ValveCommandCause.TURN_OFF)]


@pytest.mark.asyncio
async def test_underlying_valve_activity_falls_back_to_entity_minimum(hass):
    """Preserve activity detection for valves without valve control settings."""
    thermostat = MagicMock()
    thermostat.valve_demand_percent = thermostat.valve_open_percent = 30
    thermostat.now = None
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()

    valve = UnderlyingValve(
        hass=hass,
        thermostat=thermostat,
        valve_entity_id="number.valve",
    )
    hass.states.async_set("number.valve", "30", attributes={"min": 0, "max": 100})
    await hass.async_block_till_done()
    valve.startup()
    await hass.async_block_till_done()

    valve._percent_open = 30

    assert valve.should_device_be_active is True
    assert valve.is_device_active is True


@pytest.mark.asyncio
@pytest.mark.parametrize("hvac_mode", [VThermHvacMode_HEAT, VThermHvacMode_OFF])
async def test_check_initial_state_underlying_valve_closes_to_effective_floor(hass, hvac_mode):
    """Close an inactive valve to the command produced for a zero demand."""
    thermostat = MagicMock()
    thermostat.vtherm_hvac_mode = hvac_mode
    thermostat.valve_demand_percent = thermostat.valve_open_percent = 0
    thermostat.now = None
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()

    valve = UnderlyingValve(
        hass=hass,
        thermostat=thermostat,
        valve_entity_id="number.valve",
        min_opening_degree=10,
        max_opening_degree=100,
        max_closing_degree=60,
        opening_threshold=30,
        has_valve_control=True,
    )
    valve.send_percent_open = AsyncMock()
    hass.states.async_set("number.valve", "60", attributes={"min": 0, "max": 100})
    await hass.async_block_till_done()
    valve.startup()
    await hass.async_block_till_done()

    assert valve.percent_open == 40
    assert valve._raw_percent_open == 0
    valve.send_percent_open.assert_awaited_once_with(cause=ValveCommandCause.STARTUP)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("demand", "current_opening"),
    [
        (100, "40"),
        (70, "0"),
    ],
    ids=["catchup-with-demand", "incoherent-state"],
)
async def test_check_initial_state_underlying_valve_catches_up_with_restored_demand(hass, demand, current_opening):
    """Synchronize restored TPI demand before deciding whether to catch up."""
    thermostat = MagicMock()
    thermostat.valve_demand_percent = thermostat.valve_open_percent = demand
    thermostat.now = None
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()

    valve = UnderlyingValve(
        hass=hass,
        thermostat=thermostat,
        valve_entity_id="number.valve",
        min_opening_degree=10,
        max_opening_degree=100,
        max_closing_degree=60,
        opening_threshold=30,
        has_valve_control=True,
    )
    valve.send_percent_open = AsyncMock()
    hass.states.async_set("number.valve", current_opening, attributes={"min": 0, "max": 100})
    await hass.async_block_till_done()
    valve.startup()
    await hass.async_block_till_done()
    valve.send_percent_open.reset_mock()

    await valve.check_initial_state()

    assert valve._raw_percent_open == demand
    assert valve.percent_open == valve._get_controlled_percent(demand)
    assert valve.should_device_be_active is True
    valve.send_percent_open.assert_awaited_once_with(cause=ValveCommandCause.STARTUP)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "hvac_mode, last_state, expect_hvac_call",
    [
        (VThermHvacMode_OFF, VThermHvacMode_HEAT, True),
        (VThermHvacMode_OFF, VThermHvacMode_OFF, False),
        (VThermHvacMode_HEAT, VThermHvacMode_OFF, True),
        (VThermHvacMode_COOL, VThermHvacMode_HEAT, False),
        (VThermHvacMode_OFF, None, False),
        (VThermHvacMode_FAN_ONLY, STATE_UNAVAILABLE, False),
        (VThermHvacMode_COOL, STATE_UNKNOWN, False),
    ],
)
async def test_check_initial_state_underlying_climate(hass, hvac_mode, last_state, expect_hvac_call):
    """Test check_initial_state behavior for UnderlyingClimate.

    - when thermostat HVAC mode is OFF and underlying is HEAT, the climate should be turned off
    - when HVAC mode is HEAT and underlying is OFF, the climate should be turned on
    - when no last_state is provided, no action is taken
    """

    # Mock hass with async services call
    hass.services = MagicMock()
    hass.services.async_call = AsyncMock()

    # Minimal thermostat mock
    thermostat = MagicMock()
    thermostat.vtherm_hvac_mode = hvac_mode
    thermostat.now = None
    # power_manager used by turn_on/turn_off - provide safe mocks
    power_manager = MagicMock()
    power_manager.add_power_consumption_to_central_power_manager = MagicMock()
    power_manager.sub_power_consumption_to_central_power_manager = MagicMock()
    power_manager.check_power_available = AsyncMock(return_value=(True, None))
    thermostat.power_manager = power_manager
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()

    # Instantiate the UnderlyingClimate
    u = UnderlyingClimate(hass=hass, thermostat=thermostat, climate_entity_id="climate.test")
    # Replace set_hvac_mode with a mock to assert it is invoked by check_initial_state
    u.set_hvac_mode = AsyncMock()

    # Ensure no previous state
    assert u._last_known_underlying_state is None

    u.startup()

    if last_state is not None:
        hass.states.async_set("climate.test", last_state)
        await hass.async_block_till_done()

    u._hvac_mode = hvac_mode

    state_is_defined = last_state not in [None, STATE_UNAVAILABLE, STATE_UNKNOWN]
    if state_is_defined:
        # Now the state manager should be initialized
        assert u.state_manager.is_all_states_initialized is True
    else:
        # still not initialized
        assert u.state_manager.is_all_states_initialized is False

    if last_state is None:
        # no state provided -> no initial check should be done
        assert u._last_known_underlying_state is None
        u.set_hvac_mode.assert_not_awaited()
    else:
        # state provided -> check_initial_state should try to set HVAC mode
        assert u._last_known_underlying_state is not None
        # verify the stored state matches the passed state
        assert u._last_known_underlying_state.state == last_state
        if expect_hvac_call:
            u.set_hvac_mode.assert_awaited_once_with(thermostat.vtherm_hvac_mode)
        else:
            u.set_hvac_mode.assert_not_awaited()

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "hvac_mode, is_sleeping, last_state, open_percent, current_valve_opening, expect_percent_open_call",
    [
        (VThermHvacMode_OFF, False, VThermHvacMode_HEAT, 0, 20, True),
        (VThermHvacMode_OFF, False, VThermHvacMode_OFF, 0, 0, False),
        (VThermHvacMode_HEAT, False, VThermHvacMode_OFF, 0, 0, True),
        (VThermHvacMode_HEAT, False, VThermHvacMode_HEAT, 0, 20, False),
        (VThermHvacMode_OFF, False, None, None, None, False),
    ],
)
async def test_check_initial_state_underlying_climate_valve(hass, hvac_mode, is_sleeping, last_state, open_percent, current_valve_opening, expect_percent_open_call):
    """Test check_initial_state behavior for UnderlyingClimate.

    - when thermostat HVAC mode is OFF and underlying is HEAT, the climate should be turned off (ie valve set to min_open)
    - when HVAC mode is HEAT and underlying is OFF, the climate should be turned on
    - when no last_state is provided, no action is taken
    """

    # Mock hass with async services call
    hass.services = MagicMock()
    hass.services.async_call = AsyncMock()

    # Minimal thermostat mock
    thermostat = MagicMock()
    thermostat.vtherm_hvac_mode = hvac_mode
    thermostat.valve_open_percent = 35 if hvac_mode == VThermHvacMode_HEAT else 0
    thermostat.is_sleeping = is_sleeping
    thermostat.now = None
    thermostat.init_underlyings_completed = AsyncMock()
    thermostat.underlying_changed = AsyncMock()
    thermostat.init_underlyings_completed = AsyncMock()

    # power_manager used by turn_on/turn_off - provide safe mocks
    power_manager = MagicMock()
    power_manager.add_power_consumption_to_central_power_manager = MagicMock()
    power_manager.sub_power_consumption_to_central_power_manager = MagicMock()
    power_manager.check_power_available = AsyncMock(return_value=(True, None))
    thermostat.power_manager = power_manager

    # underlying climate
    under_climate = UnderlyingClimate(hass=hass, thermostat=thermostat, climate_entity_id="climate.test")
    under_climate._hvac_mode = VThermHvacMode_OFF
    under_climate.set_hvac_mode = AsyncMock()
    under_climate.check_initial_state = AsyncMock()

    # Instantiate the UnderlyingClimateValve
    u = UnderlyingValveRegulation(hass=hass, thermostat=thermostat, climate_underlying=under_climate, opening_degree_entity_id="number.opening",
        closing_degree_entity_id="number.closing",
        min_opening_degree=13,
        max_opening_degree=93,
        max_closing_degree=10,
        opening_threshold=7)

    # Ensure no previous state
    assert u._last_known_underlying_state is None

    u._hvac_mode = hvac_mode
    u._percent_open = open_percent

    # Replace set_hvac_mode with a mock to assert it is invoked by check_initial_state
    u.set_hvac_mode = AsyncMock()

    # Mock send_percent_open and set_hvac_mode
    u.send_percent_open = AsyncMock()

    # Init opening state
    if last_state is not None:
        hass.states.async_set("number.opening", current_valve_opening, attributes={ "min": 10, "max": 93 })
        await hass.async_block_till_done()

    # startup after init this time
    await u.async_startup()
    assert u.state_manager.is_all_states_initialized is False  # closing degree is missing

    # Init closing state
    if last_state is not None:
        hass.states.async_set("number.closing", current_valve_opening, attributes={ "min": 0, "max": 100 })
        await hass.async_block_till_done()

        assert u.state_manager.is_all_states_initialized is True  # this time all states are initialized

    under_climate.startup()
    assert under_climate.state_manager.is_all_states_initialized is False  # climate state is missing
    if last_state is not None:
        # provide also the climate state
        hass.states.async_set("climate.test", last_state)
        await hass.async_block_till_done()

    state_is_defined = last_state not in [None, STATE_UNAVAILABLE, STATE_UNKNOWN]
    if state_is_defined:
        # Now the state manager should be initialized
        assert under_climate.state_manager.is_all_states_initialized is True
    else:
        # still not initialized
        assert under_climate.state_manager.is_all_states_initialized is False

    if last_state is None:
        # no state provided -> no initial check should be done
        assert u._last_known_underlying_state is None
        assert u.set_hvac_mode.await_count == 0
        assert under_climate.check_initial_state.await_count == 0
        assert under_climate.set_hvac_mode.await_count == 0
    else:
        # state provided -> check_initial_state should try to set HVAC mode
        assert u._last_known_underlying_state is not None
        # verify the stored state matches the passed state
        assert u._last_known_underlying_state.state == str(current_valve_opening)
        if expect_percent_open_call:
            u.send_percent_open.assert_awaited_once()
            # 7 is opening_threshold
            expected_percent = 7 if hvac_mode == VThermHvacMode_OFF else thermostat.valve_open_percent
            assert u._percent_open == expected_percent
        else:
            u.send_percent_open.assert_not_awaited()

        # the valve regulation underlying drives the valve opening, never the climate mode
        under_climate.set_hvac_mode.assert_not_awaited()
        under_climate.check_initial_state.assert_awaited_once()
