""" Tests for recalibrate valves service in thermostat_climate_valve.py """
# pylint: disable=protected-access, wildcard-import, unused-wildcard-import

import asyncio
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import State
from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat.const import *
from custom_components.versatile_thermostat.const import CONF_THERMOSTAT_CLIMATE
from custom_components.versatile_thermostat.thermostat_climate_valve import ThermostatOverClimateValve
from custom_components.versatile_thermostat.underlyings import UnderlyingEntity, UnderlyingEntityType
from .commons import create_thermostat
from .test_inhibition import OPENING, heating_climate_valve_vtherm


class DummyUnderlying:
    """ Dummy underlying with valve regulation support for testing """
    def __init__(self, opening, closing):
        self.opening_degree_entity_id = opening
        self.closing_degree_entity_id = closing

    async def send_value_to_number(self, entity_id, value):
        """ Simulate sending value to number entity """
        await asyncio.sleep(0)


async def test_recalibration_publishes_observed_valve_opening(
    hass, fake_temp_sensor, fake_ext_temp_sensor
):
    """A forced valve opening during recalibration is published without boiler demand."""
    thermostat, _, _, _ = await heating_climate_valve_vtherm(hass, fake_temp_sensor)

    async with thermostat._recalibrate_lock:
        await thermostat.async_set_hvac_mode(VThermHvacMode_OFF, ignore_lock=True)
        await hass.async_block_till_done()
        assert float(hass.states.get(OPENING).state) == 0
        assert hass.states.get(thermostat.entity_id).attributes["specific_states"]["device_actives"] == []

        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": OPENING, "value": 100},
            blocking=True,
        )
        await hass.async_block_till_done()

        assert float(hass.states.get(OPENING).state) == 100
        assert thermostat.device_actives == [OPENING]
        state = hass.states.get(thermostat.entity_id)
        assert state.attributes["hvac_action"] == "off"
        assert state.attributes["specific_states"]["devices_calling_for_boiler"] == []
        assert state.attributes["specific_states"]["device_actives"] == [OPENING]

        with patch.object(thermostat, "async_write_ha_state", wraps=thermostat.async_write_ha_state) as write_state:
            await hass.services.async_call(
                "number", "set_value", {"entity_id": OPENING, "value": 50}, blocking=True
            )
            await hass.async_block_till_done()
            write_state.assert_not_called()

        await hass.services.async_call(
            "number", "set_value", {"entity_id": OPENING, "value": 0}, blocking=True
        )
        await hass.async_block_till_done()
        state = hass.states.get(thermostat.entity_id)
        assert state.attributes["specific_states"]["device_actives"] == []
        assert state.attributes["specific_states"]["devices_calling_for_boiler"] == []
        assert state.attributes["hvac_action"] == "off"


async def test_recalibration_coordinates_repairs_through_restoration(
    hass, fake_temp_sensor, fake_ext_temp_sensor
):
    """Recalibration drains in-flight repair and excludes repair through restoration."""
    thermostat, _, _, _ = await heating_climate_valve_vtherm(hass, fake_temp_sensor)
    manager = thermostat.repair_incorrect_state_manager
    climate, valve = thermostat.all_underlying_entities
    manager._ready_start_time = datetime.now(timezone.utc) - timedelta(seconds=31)
    manager._consecutive_repair_count = 2
    climate._last_command_sent_datetime = thermostat.now - timedelta(seconds=30)
    entered, finish = asyncio.Event(), asyncio.Event()
    waiting_for_idle = asyncio.Event()
    restore_started, restore_finish = asyncio.Event(), asyncio.Event()
    delays = asyncio.Queue()
    wait_idle = manager._repairs_idle.wait
    original_update_states = thermostat.update_states

    async def repair_in_flight():
        entered.set()
        await finish.wait()
        return True

    async def observe_idle_wait():
        waiting_for_idle.set()
        return await wait_idle()

    async def controlled_sleep(delay):
        release = asyncio.Event()
        delays.put_nowait((delay, release))
        await release.wait()

    async def controlled_update_states(*args, **kwargs):
        if not thermostat._recalibrate_lock.locked():
            restore_started.set()
            await restore_finish.wait()
        return await original_update_states(*args, **kwargs)

    with (
        patch.object(climate, "check_and_repair", new=AsyncMock(side_effect=repair_in_flight)) as climate_repair,
        patch.object(valve, "check_and_repair", new_callable=AsyncMock) as valve_repair,
        patch.object(manager._repairs_idle, "wait", side_effect=observe_idle_wait),
        patch.object(thermostat, "async_set_hvac_mode", wraps=thermostat.async_set_hvac_mode) as set_mode,
        patch.object(valve, "send_value_to_number", wraps=valve.send_value_to_number) as write_valve,
        patch.object(thermostat, "update_states", side_effect=controlled_update_states),
        patch.object(thermostat.window_manager, "manage_window_auto", wraps=thermostat.window_manager.manage_window_auto) as window_check,
        patch.object(thermostat.safety_manager, "refresh_and_update_if_changed", wraps=thermostat.safety_manager.refresh_and_update_if_changed) as safety_check,
        patch("custom_components.versatile_thermostat.thermostat_climate_valve.asyncio", SimpleNamespace(sleep=controlled_sleep)),
    ):
        check = asyncio.create_task(manager.check_and_repair())
        await entered.wait()
        await thermostat.service_recalibrate_valves(30)
        await waiting_for_idle.wait()
        set_mode.assert_not_awaited()
        finish.set()
        assert await check is True
        assert manager._consecutive_repair_count == 2
        valve_repair.assert_not_awaited()

        for phase, expected_delay in enumerate((5, 30, 30, 30)):
            delay, release = await asyncio.wait_for(delays.get(), timeout=5)
            assert delay == expected_delay
            if phase in (2, 3):
                assert any(
                    call.args == (OPENING, 100 if phase == 2 else 0)
                    for call in write_valve.await_args_list
                )
            writes_before_cycle = write_valve.await_count
            previous_window_checks = window_check.await_count
            previous_safety_checks = safety_check.await_count
            await thermostat.async_control_heating(timestamp=thermostat.now)
            assert window_check.await_count == previous_window_checks + 1
            assert safety_check.await_count == previous_safety_checks + 1
            assert manager._consecutive_repair_count == 2
            assert climate_repair.await_count == 1
            valve_repair.assert_not_awaited()
            if phase in (2, 3):
                assert write_valve.await_count == writes_before_cycle
            release.set()

        await asyncio.wait_for(restore_started.wait(), timeout=5)
        assert await manager.check_and_repair() is False
        assert manager._consecutive_repair_count == 2
        restore_finish.set()
        await asyncio.wait_for(manager._repairs_allowed.wait(), timeout=5)
        climate._last_command_sent_datetime = thermostat.now - timedelta(seconds=30)
        assert await manager.check_and_repair() is True
        assert manager._consecutive_repair_count == 3

    assert thermostat.requested_hvac_mode == VThermHvacMode_HEAT


async def test_underlying_publishes_changed_boiler_eligibility(hass):
    """A boiler eligibility change is published even when activity and action stay unchanged."""
    thermostat = MagicMock()
    thermostat.hvac_action = "heating"
    thermostat.calculate_hvac_action.return_value = "heating"
    thermostat.is_used_by_central_boiler = False
    thermostat.device_actives = [OPENING]
    thermostat.devices_calling_for_boiler = []
    thermostat.extra_state_attributes = {
        "specific_states": {
            "device_actives": [OPENING],
            "devices_calling_for_boiler": [OPENING],
        }
    }
    underlying = UnderlyingEntity(hass, thermostat, UnderlyingEntityType.CLIMATE, "climate.test")
    underlying._is_initialized = True
    state = State("climate.test", "heat")

    await underlying._underlying_changed("climate.test", state, state)

    thermostat.update_custom_attributes.assert_called_once()
    thermostat.async_write_ha_state.assert_called_once()


@pytest.mark.asyncio
async def test_recalibrate_starts_task(hass, skip_hass_states_get, monkeypatch):
    """ Test that recalibrate valves service starts a background task """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="name",
        unique_id="unique",
        data={
            CONF_NAME: "name",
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
        },
    )
    # Create a thermostat using helper
    thermostat:ThermostatOverClimateValve = await create_thermostat(hass, entry, "climate.name")

    # patch underlyings valve regulation to include our dummy underlying
    dummy = DummyUnderlying("number.mock_opening_degree", "number.mock_closing_degree")
    thermostat._underlyings_valve_regulation = [dummy]

    called = {}

    def fake_create_task(coro):
        """Schedule and retain the background task for test cleanup."""
        task = asyncio.get_running_loop().create_task(coro)
        called["task"] = task
        return task

    monkeypatch.setattr(hass, "async_create_task", fake_create_task)

    result = await thermostat.service_recalibrate_valves(0)

    try:
        assert isinstance(result, dict)
        assert result.get("message") == "calibrage en cours"
        assert isinstance(called.get("task"), asyncio.Task)
    finally:
        task = called.get("task")
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


@pytest.mark.asyncio
async def test_recalibrate_concurrent_guard(hass, skip_hass_states_get, monkeypatch):
    """ Test that recalibrate valves service refuses to start if already running """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="name",
        unique_id="unique",
        data={
            CONF_NAME: "name",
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
        },
    )
    thermostat = await create_thermostat(hass, entry, "climate.name")

    dummy = DummyUnderlying("number.mock_opening_degree", "number.mock_closing_degree")
    thermostat._underlyings_valve_regulation = [dummy]

    called = {}

    def fake_create_task(coro):
        # do not swallow the coroutine: schedule to run and mark called
        called["task"] = True
        try:
            asyncio.get_running_loop().create_task(coro)
        except RuntimeError:
            asyncio.create_task(coro)

    monkeypatch.setattr(hass, "async_create_task", fake_create_task)

    thermostat._recalibrate_lock = asyncio.Lock()
    await thermostat._recalibrate_lock.acquire()

    result = await thermostat.service_recalibrate_valves(0)

    assert isinstance(result, dict)
    assert result.get("message") == "recalibrage en cours"
    assert called.get("task", False) is False

    thermostat._recalibrate_lock.release()

    # The refused request must not have left the lock in a state that blocks the
    # next legitimate request.
    assert thermostat._recalibrate_lock.locked() is False


@pytest.mark.asyncio
async def test_recalibrate_overlapping_requests_before_lock_is_taken(
    hass, skip_hass_states_get, monkeypatch
):
    """Two requests arriving before the background task takes the lock.

    The service checks the lock synchronously, but the lock is only acquired
    when the background coroutine starts. Two immediate requests therefore both
    schedule a task and both report a recalibration in progress: the guard only
    protects against a recalibration that has already started. This test pins
    that ordering so a change of the guard is visible.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="name",
        unique_id="unique",
        data={
            CONF_NAME: "name",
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
        },
    )
    thermostat = await create_thermostat(hass, entry, "climate.name")

    dummy = DummyUnderlying("number.mock_opening_degree", "number.mock_closing_degree")
    thermostat._underlyings_valve_regulation = [dummy]

    # Keep the background coroutines unstarted so that the lock is never taken
    scheduled = []

    def fake_create_task(coro):
        scheduled.append(coro)
        return None

    monkeypatch.setattr(hass, "async_create_task", fake_create_task)

    try:
        first = await thermostat.service_recalibrate_valves(0)
        assert first.get("message") == "calibrage en cours"
        assert len(scheduled) == 1
        assert thermostat._recalibrate_lock.locked() is False

        second = await thermostat.service_recalibrate_valves(0)
        assert second.get("message") == "calibrage en cours"
        # The second request is not refused: the not-yet-started task is invisible
        assert len(scheduled) == 2
        assert thermostat._recalibrate_lock.locked() is False
    finally:
        for coro in scheduled:
            coro.close()

    # Once a recalibration did start, the same request is refused and nothing new
    # is scheduled.
    await thermostat._recalibrate_lock.acquire()
    try:
        refused = await thermostat.service_recalibrate_valves(0)
        assert refused.get("message") == "recalibrage en cours"
        assert len(scheduled) == 2
    finally:
        thermostat._recalibrate_lock.release()
