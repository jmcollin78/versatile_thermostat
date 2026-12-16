# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

"""Test the race condition during thermostat reload.

With CycleScheduler, cycle timers are centralized. This test verifies
that cancel_cycle() properly cancels all scheduled actions, preventing
ghost sessions after a reload.
"""

from datetime import datetime, timedelta
import logging

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .test_inhibition import PRESETS, SWITCH, advance, switch_entry

logging.getLogger().setLevel(logging.DEBUG)


async def _partial_cycle(hass: HomeAssistant, fake_temp_sensor) -> tuple:
    """A thermostat running a partial cycle, which schedules both a tick handle and a cycle-end handle"""
    entry = switch_entry()
    vtherm: BaseThermostat = await create_thermostat(hass, entry, "climate.theoverswitchmockname", temps=PRESETS)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    # A room slightly colder than the target gives a demand between 0 and 100 %
    fake_temp_sensor.set_native_value(18)
    await hass.async_block_till_done()
    await advance(hass, vtherm, 1)

    assert vtherm.cycle_scheduler._tick_unsub is not None
    assert vtherm.cycle_scheduler._cycle_end_unsub is not None
    assert hass.states.get(SWITCH).state == STATE_ON
    return entry, vtherm


@pytest.mark.parametrize("expected_lingering_timers", [False])
async def test_cycle_scheduler_cancel_cycle_clears_the_running_handles(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_send_event,
    fake_underlying_switch: MockSwitch,
    fake_temp_sensor,
    fake_ext_temp_sensor,
):
    """A direct cancellation clears the handles of the running cycle."""
    _, vtherm = await _partial_cycle(hass, fake_temp_sensor)

    await vtherm.cycle_scheduler.cancel_cycle()

    assert vtherm.cycle_scheduler._tick_unsub is None
    assert vtherm.cycle_scheduler._cycle_end_unsub is None
    assert vtherm.cycle_scheduler.is_cycle_running is False


@pytest.mark.parametrize("expected_lingering_timers", [False])
async def test_cycle_scheduler_cancel_on_remove(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_send_event,
    fake_underlying_switch: MockSwitch,
    fake_temp_sensor,
    fake_ext_temp_sensor,
):
    """Removing the thermostat clears the pending timers, so no ghost cycle survives the reload."""
    entry, vtherm = await _partial_cycle(hass, fake_temp_sensor)
    scheduler = vtherm.cycle_scheduler

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert scheduler._tick_unsub is None
    assert scheduler._cycle_end_unsub is None
    assert scheduler.is_cycle_running is False

    # Past the cycle end and the two next cycle starts: the device is left untouched
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=10))
    await hass.async_block_till_done()
    assert scheduler._tick_unsub is None
    assert scheduler._cycle_end_unsub is None


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_underlying_switch_callbacks_cleared_after_remove(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_send_event,
    fake_underlying_switch: MockSwitch,
):
    """Test that cycle callbacks are cleared after remove_entity()."""
    tz = get_tz(hass)
    now: datetime = datetime.now(tz=tz)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId3",
        data={
            CONF_NAME: "TheOverSwitchMockName3",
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
            CONF_HEATER: "switch.mock_switch",
            CONF_MINIMAL_ACTIVATION_DELAY: 0,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
        },
    )

    entity: BaseThermostat = await create_thermostat(
        hass, entry, "climate.theoverswitchmockname3"
    )
    assert entity

    underlying = entity.underlying_entity(0)
    assert underlying is not None

    # Register a callback
    callback_called = False

    async def test_callback(**kwargs):
        nonlocal callback_called
        callback_called = True

    underlying.register_cycle_callback(test_callback)
    assert len(underlying._on_cycle_start_callbacks) == 1

    # Remove entity
    underlying.remove_entity()

    # Callbacks should be cleared
    assert len(underlying._on_cycle_start_callbacks) == 0, (
        "Callbacks should be cleared after remove_entity()"
    )
