""" Tests for recalibrate valves service in thermostat_climate_valve.py """
# pylint: disable=protected-access, wildcard-import, unused-wildcard-import

import asyncio
from contextlib import suppress

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat.const import *
from custom_components.versatile_thermostat.const import CONF_THERMOSTAT_CLIMATE
from custom_components.versatile_thermostat.thermostat_climate_valve import ThermostatOverClimateValve
from .commons import create_thermostat


class DummyUnderlying:
    """ Dummy underlying with valve regulation support for testing """
    def __init__(self, opening, closing):
        self.opening_degree_entity_id = opening
        self.closing_degree_entity_id = closing

    async def send_value_to_number(self, entity_id, value):
        """ Simulate sending value to number entity """
        await asyncio.sleep(0)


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
