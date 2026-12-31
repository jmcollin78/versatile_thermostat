# pylint: disable=unused-argument, line-too-long, protected-access
"""Test the FeatureRepairIncorrectStateManager"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from unittest.mock import PropertyMock, AsyncMock, MagicMock, patch

import pytest

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.feature_repair_incorrect_state_manager import (
    FeatureRepairIncorrectStateManager,
)
from custom_components.versatile_thermostat.const import (
    CONF_REPAIR_INCORRECT_STATE,
    REPAIR_MAX_ATTEMPTS,
    REPAIR_MIN_DELAY_AFTER_INIT_SEC,
)
from custom_components.versatile_thermostat.underlyings import UnderlyingClimate, UnderlyingSwitch, UnderlyingValve, UnderlyingValveRegulation
from custom_components.versatile_thermostat.external_manager import ExternalManager
from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

logging.getLogger().setLevel(logging.DEBUG)

MANAGER_LOGGER = "custom_components.versatile_thermostat.feature_repair_incorrect_state_manager"


@pytest.mark.parametrize("hvac_mode", [HVACMode.OFF, HVACMode.HEAT])
@pytest.mark.parametrize("on_percent", [0.0, 0.000001, 0.5])
@pytest.mark.parametrize("commanded_on", [False, True])
async def test_switch_repair_requires_current_demand_for_on(hass: HomeAssistant, hvac_mode, on_percent, commanded_on):
    """A stale ON state cannot restart a heater without a current heating demand."""
    thermostat = MagicMock(is_inversed=False)
    thermostat.hvac_mode = hvac_mode
    thermostat.on_percent = on_percent
    underlying = UnderlyingSwitch(hass, thermostat, "climate.pellet_stove", 0, "set_hvac_mode/hvac_mode:heat", "set_hvac_mode/hvac_mode:off")
    underlying._is_on_part_running = commanded_on
    underlying._is_initialized = True
    underlying._state_manager.get_state = MagicMock(return_value=State(underlying.entity_id, "off" if commanded_on else "heat"))
    expected_repair = not commanded_on or (hvac_mode != HVACMode.OFF and on_percent > 0)

    with patch.object(underlying, "turn_on", new_callable=AsyncMock) as turn_on, patch.object(underlying, "turn_off", new_callable=AsyncMock) as turn_off:
        assert await underlying.check_and_repair() is expected_repair
        assert turn_on.await_count == int(expected_repair and commanded_on)
        assert turn_off.await_count == int(expected_repair and not commanded_on)


@pytest.mark.parametrize("entity_type", ["switch", "climate", "valve", "valve_regulation"])
@pytest.mark.parametrize("age, eligible", [(0, False), (9.999, False), (10, True), (10.001, True)])
async def test_repair_manager_command_grace(hass: HomeAssistant, caplog, age, eligible, entity_type):
    """The manager skips the underlying check until its command is ten seconds old."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=BaseThermostat)
    thermostat.name = "thermostat"
    thermostat.is_ready = True
    thermostat.now = now
    underlying = MagicMock()
    underlying.entity_id = f"{entity_type}.heater"
    underlying.last_command_sent_datetime = now - timedelta(seconds=age)
    underlying.check_and_repair = AsyncMock(return_value=True)
    thermostat.all_underlying_entities = [underlying]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=REPAIR_MIN_DELAY_AFTER_INIT_SEC + 1)
    caplog.set_level(logging.WARNING, logger=MANAGER_LOGGER)

    assert await manager.check_and_repair() is eligible
    assert underlying.check_and_repair.await_count == int(eligible)
    assert manager._consecutive_repair_count == int(eligible)
    assert bool([record for record in caplog.records if record.name == MANAGER_LOGGER and record.levelno == logging.WARNING]) is eligible


async def test_repair_manager_independent_commands_and_counters(hass: HomeAssistant):
    """Recent commands skip only their own object and leave global accounting intact."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=BaseThermostat)
    thermostat.name = "thermostat"
    thermostat.is_ready = True
    thermostat.now = now
    underlyings = [MagicMock(entity_id=name, check_and_repair=AsyncMock(return_value=True)) for name in ("switch.heater", "climate.heater", "number.valve", "number.regulation")]
    for underlying, age in zip(underlyings, (0, 10, 9, 20)):
        underlying.last_command_sent_datetime = now - timedelta(seconds=age)
    thermostat.all_underlying_entities = underlyings
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=REPAIR_MIN_DELAY_AFTER_INIT_SEC + 1)

    assert await manager.check_and_repair() is True
    assert [underlying.check_and_repair.await_count for underlying in underlyings] == [0, 1, 0, 1]
    assert manager._consecutive_repair_count == 1
    for underlying in underlyings:
        underlying.last_command_sent_datetime = now
    assert await manager.check_and_repair() is False
    assert manager._consecutive_repair_count == 0
    thermostat.now = now + timedelta(seconds=10)
    assert await manager.check_and_repair() is True
    assert [underlying.check_and_repair.await_count for underlying in underlyings] == [1, 2, 1, 2]
    assert manager._consecutive_repair_count == 1


@pytest.mark.parametrize("kind", ["switch", "climate", "valve", "regulation"])
@pytest.mark.parametrize("age, eligible", [(0, False), (9.999, False), (10, True), (10.001, True)])
async def test_real_underlying_repair_grace_and_direct_check(hass: HomeAssistant, kind, age, eligible):
    """The manager gates real underlying checks; direct checks retain their corrections."""
    now = datetime.now(timezone.utc)
    scheduled = []
    thermostat = MagicMock()
    thermostat.external_manager = ExternalManager(thermostat)
    thermostat.name = "thermostat"
    thermostat.now = now
    thermostat.is_ready = True
    thermostat.is_inversed = False
    thermostat.hvac_mode = HVACMode.HEAT
    thermostat.vtherm_hvac_mode = VThermHvacMode_HEAT
    thermostat.get_underlying_hvac_mode.side_effect = lambda value: value
    thermostat.power_manager.check_power_available = AsyncMock(return_value=(True, None))
    if kind == "switch":
        underlying = UnderlyingSwitch(hass, thermostat, "switch.test", 0)
        underlying._is_on_part_running = True
        state = State(underlying.entity_id, "off")
    elif kind == "climate":
        underlying = UnderlyingClimate(hass, thermostat, "climate.test")
        state = State(underlying.entity_id, HVACMode.OFF)
    elif kind == "valve":
        underlying = UnderlyingValve(hass, thermostat, "number.test")
        state = State(underlying.entity_id, "0")
    else:
        climate = UnderlyingClimate(hass, thermostat, "climate.test")
        underlying = UnderlyingValveRegulation(hass, thermostat, "number.test", "number.closing", climate)
        state = State(underlying.entity_id, "0")
    underlying._is_initialized = True
    underlying._state_manager.get_state = MagicMock(return_value=state)
    underlying._last_command_sent_datetime = now - timedelta(seconds=age)
    if kind in ("valve", "regulation"):
        underlying._hvac_mode = VThermHvacMode_HEAT
        underlying._percent_open = 40
        underlying._last_sent_opening_value = 40
    thermostat.all_underlying_entities = [underlying]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    thermostat.repair_incorrect_state_manager = manager
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    with (
        patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later", side_effect=lambda hass, delay, cb: scheduled.append((delay, cb)) or (lambda: None)),
        patch.object(underlying, "check_and_repair", new=AsyncMock(wraps=underlying.check_and_repair)) as check,
    ):
        # A climate sends nothing at once: the mode travels with the repair scheduled 2 s later, which is also when the grace period restarts
        immediate = {"regulation": 2, "climate": 0}.get(kind, 1)
        assert await manager.check_and_repair() is eligible
        assert check.await_count == int(eligible)
        assert service.await_count == immediate * int(eligible)
        assert len(scheduled) == int(eligible and kind == "climate")
        if not eligible:
            assert await underlying.check_and_repair() is True
            assert service.await_count == immediate
            assert len(scheduled) == int(kind == "climate")
        if scheduled:
            # the scheduled repair sends the mode to the device that stayed off
            await scheduled[0][1](None)
            assert service.await_count >= 1
            assert service.await_args_list[0].args[1] == "set_hvac_mode"


@pytest.mark.parametrize("initial_count", [2, REPAIR_MAX_ATTEMPTS])
async def test_suspended_checks_preserve_repair_count(hass: HomeAssistant, initial_count):
    """Suspended cycles do not check devices or advance normal or cooldown counts."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(name="thermostat", now=now, is_ready=True)
    thermostat.all_underlying_entities = [
        MagicMock(last_command_sent_datetime=now - timedelta(seconds=30), check_and_repair=AsyncMock(return_value=True))
    ]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    manager._consecutive_repair_count = initial_count

    async with manager.suspend_repairs():
        assert await manager.check_and_repair() is False
        assert manager._consecutive_repair_count == initial_count
        thermostat.all_underlying_entities[0].check_and_repair.assert_not_awaited()

    assert await manager.check_and_repair() is (initial_count < REPAIR_MAX_ATTEMPTS)
    assert manager._consecutive_repair_count == initial_count + 1


@pytest.mark.parametrize("initial_count", [2, 2 * REPAIR_MAX_ATTEMPTS - 1])
async def test_suspension_drains_inflight_repairs_and_defers_climate_correction(hass: HomeAssistant, initial_count):
    """An interrupted cycle stops after its in-flight repair without changing its count."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(name="thermostat", now=now, is_ready=True)
    entered, finish = asyncio.Event(), asyncio.Event()
    waiting_for_idle, suspended, resume = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def repair_first():
        entered.set()
        await finish.wait()
        return True

    underlyings = [
        MagicMock(entity_id="climate.first", last_command_sent_datetime=now - timedelta(seconds=30), check_and_repair=AsyncMock(side_effect=repair_first)),
        MagicMock(entity_id="number.second", last_command_sent_datetime=now - timedelta(seconds=30), check_and_repair=AsyncMock(return_value=True)),
    ]
    thermostat.all_underlying_entities = underlyings
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    manager._consecutive_repair_count = initial_count
    wait_idle = manager._repairs_idle.wait

    async def observe_idle_wait():
        waiting_for_idle.set()
        return await wait_idle()

    async def exclusive_operation():
        async with manager.suspend_repairs():
            suspended.set()
            await resume.wait()

    async with asyncio.TaskGroup() as tasks:
        check = tasks.create_task(manager.check_and_repair())
        await entered.wait()
        with patch.object(manager._repairs_idle, "wait", side_effect=observe_idle_wait):
            tasks.create_task(exclusive_operation())
            await waiting_for_idle.wait()
            assert not suspended.is_set()
            assert await manager.check_and_repair() is False
            finish.set()
            assert await check is True
            await suspended.wait()

        interrupted_count = manager._consecutive_repair_count
        underlyings[1].check_and_repair.assert_not_awaited()
        deferred = AsyncMock()
        callback_started = asyncio.Event()

        async def run_callback():
            callback_started.set()
            await manager.run_deferred_repair(deferred)

        callback = tasks.create_task(run_callback())
        await callback_started.wait()
        assert not callback.done()
        resume.set()

    deferred.assert_awaited_once()
    assert interrupted_count == initial_count


async def test_suspension_waits_for_inflight_deferred_repair(hass: HomeAssistant):
    """A climate correction already sending commands completes before exclusivity."""
    manager = FeatureRepairIncorrectStateManager(MagicMock(), hass)
    entered, finish = asyncio.Event(), asyncio.Event()
    waiting_for_idle, suspended, resume = asyncio.Event(), asyncio.Event(), asyncio.Event()
    wait_idle = manager._repairs_idle.wait

    async def repair():
        entered.set()
        await finish.wait()

    async def observe_idle_wait():
        waiting_for_idle.set()
        return await wait_idle()

    async def exclusive_operation():
        async with manager.suspend_repairs():
            suspended.set()
            await resume.wait()

    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(manager.run_deferred_repair(repair))
        await entered.wait()
        with patch.object(manager._repairs_idle, "wait", side_effect=observe_idle_wait):
            tasks.create_task(exclusive_operation())
            await waiting_for_idle.wait()
            assert not suspended.is_set()
            finish.set()
            await suspended.wait()
        resume.set()


async def test_overlapping_checks_after_cooldown_keep_both_attempts(hass: HomeAssistant):
    """Concurrent retry cycles do not reset the repair count more than once."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(name="thermostat", now=now, is_ready=True)
    both_entered, finish = asyncio.Event(), asyncio.Event()
    entered = 0

    async def repair():
        nonlocal entered
        entered += 1
        if entered == 2:
            both_entered.set()
        await finish.wait()
        return True

    thermostat.all_underlying_entities = [
        MagicMock(entity_id="switch.test", last_command_sent_datetime=now - timedelta(seconds=30), check_and_repair=AsyncMock(side_effect=repair))
    ]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    manager._consecutive_repair_count = 2 * REPAIR_MAX_ATTEMPTS - 1

    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(manager.check_and_repair())
        tasks.create_task(manager.check_and_repair())
        await both_entered.wait()
        finish.set()

    assert manager._consecutive_repair_count == 2


async def test_delayed_climate_correction_rechecks_mode_after_suspension(hass: HomeAssistant):
    """A queued mode correction does not send its obsolete command after restoration."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(name="thermostat", now=now, is_ready=True)
    thermostat.external_manager = ExternalManager(thermostat)
    thermostat.vtherm_hvac_mode = VThermHvacMode_HEAT
    thermostat.get_underlying_hvac_mode.side_effect = lambda value: value
    thermostat.power_manager.check_power_available = AsyncMock(return_value=(True, None))
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    thermostat.repair_incorrect_state_manager = manager
    underlying = UnderlyingClimate(hass, thermostat, "climate.test")
    underlying._state_manager.get_state = MagicMock(return_value=State(underlying.entity_id, HVACMode.OFF))
    scheduled = []
    waiting = asyncio.Event()
    wait_allowed = manager._repairs_allowed.wait

    async def observe_allowed_wait():
        waiting.set()
        return await wait_allowed()

    with (
        patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later", side_effect=lambda hass, delay, cb: scheduled.append(cb) or (lambda: None)),
        patch.object(manager._repairs_allowed, "wait", side_effect=observe_allowed_wait),
    ):
        await underlying.set_hvac_mode(VThermHvacMode_HEAT)
        assert len(scheduled) == 1
        async with manager.suspend_repairs():
            callback = asyncio.create_task(scheduled[0](None))
            await waiting.wait()
            service.assert_not_awaited()
            thermostat.vtherm_hvac_mode = VThermHvacMode_OFF
        await callback
        service.assert_not_awaited()


async def test_suspension_releases_after_failure_and_cancellation(hass: HomeAssistant):
    """Failed or cancelled exclusive work does not leave repair suspended."""
    manager = FeatureRepairIncorrectStateManager(MagicMock(), hass)
    with pytest.raises(RuntimeError, match="operation failed"):
        async with manager.suspend_repairs():
            raise RuntimeError("operation failed")
    assert manager._repairs_allowed.is_set()

    suspended = asyncio.Event()
    never = asyncio.Event()

    async def exclusive_operation():
        async with manager.suspend_repairs():
            suspended.set()
            await never.wait()

    task = asyncio.create_task(exclusive_operation())
    await suspended.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert manager._repairs_allowed.is_set()
    repair = AsyncMock()
    await manager.run_deferred_repair(repair)
    repair.assert_awaited_once()


@pytest.mark.parametrize("kind", ["switch", "climate", "valve", "regulation"])
@pytest.mark.parametrize("observed", [None, "unknown", "unavailable"])
async def test_repair_preserves_missing_and_unavailable_state_behavior(hass: HomeAssistant, kind, observed):
    """The manager leaves each underlying's existing unavailable-state behavior intact."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(name="thermostat", now=now, is_ready=True, is_inversed=False)
    thermostat.external_manager = ExternalManager(thermostat)
    thermostat.hvac_mode = HVACMode.HEAT
    thermostat.vtherm_hvac_mode = VThermHvacMode_HEAT
    thermostat.get_underlying_hvac_mode.side_effect = lambda value: value
    thermostat.power_manager.check_power_available = AsyncMock(return_value=(True, None))
    if kind == "switch":
        underlying = UnderlyingSwitch(hass, thermostat, "switch.test", 0)
        underlying._is_on_part_running = True
    elif kind == "climate":
        underlying = UnderlyingClimate(hass, thermostat, "climate.test")
    elif kind == "valve":
        underlying = UnderlyingValve(hass, thermostat, "number.test")
    else:
        climate = UnderlyingClimate(hass, thermostat, "climate.test")
        underlying = UnderlyingValveRegulation(hass, thermostat, "number.test", None, climate)
    underlying._is_initialized = True
    underlying._state_manager.get_state = MagicMock(return_value=State(underlying.entity_id, observed) if observed is not None else None)
    if kind in ("valve", "regulation"):
        underlying._hvac_mode = VThermHvacMode_HEAT
        underlying._percent_open = 40
        underlying._last_sent_opening_value = 40
    thermostat.all_underlying_entities = [underlying]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    manager._ready_start_time = now - timedelta(seconds=31)
    expected_repair = kind == "climate" and observed is not None
    scheduled = []
    with (
        patch("homeassistant.core.ServiceRegistry.async_call", new_callable=AsyncMock) as service,
        patch("custom_components.versatile_thermostat.underlyings.async_call_later", side_effect=lambda hass, delay, cb: scheduled.append((delay, cb)) or (lambda: None)),
    ):
        assert await manager.check_and_repair() is expected_repair
        # A climate sends nothing at once: the repair is scheduled and sends the mode 2 s later
        assert service.await_count == (0 if kind == "climate" else int(expected_repair))
        assert len(scheduled) == int(kind == "climate" and expected_repair)


async def test_repair_manager_readiness_disabled_and_pause(hass: HomeAssistant):
    """Disabled, startup and pause paths retain their existing accounting and checks."""
    now = datetime.now(timezone.utc)
    thermostat = MagicMock(spec=BaseThermostat)
    thermostat.name = "thermostat"
    thermostat.now = now
    thermostat.is_ready = True
    underlying = MagicMock(entity_id="switch.test", last_command_sent_datetime=now, check_and_repair=AsyncMock(return_value=True))
    thermostat.all_underlying_entities = [underlying]
    manager = FeatureRepairIncorrectStateManager(thermostat, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: False})
    assert await manager.check_and_repair() is False
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    thermostat.is_ready = False
    assert await manager.check_and_repair() is False
    assert manager._ready_start_time is None
    thermostat.is_ready = True
    assert await manager.check_and_repair() is False
    assert await manager.check_and_repair() is False
    manager._ready_start_time = now - timedelta(seconds=31)
    manager._consecutive_repair_count = REPAIR_MAX_ATTEMPTS
    assert await manager.check_and_repair() is False
    assert manager._consecutive_repair_count == REPAIR_MAX_ATTEMPTS + 1
    underlying.check_and_repair.assert_not_awaited()


async def test_repair_manager_pause_and_retry_logs(hass: HomeAssistant, caplog):
    """When an underlying never converges, repairs are paused for
    REPAIR_MAX_ATTEMPTS - 1 cycles and then retried. The logs must describe
    that pause/retry and must not claim that repairs were stopped."""

    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).is_ready = PropertyMock(return_value=True)
    fake_vtherm.now = datetime.now(timezone.utc)

    # An underlying whose state never matches the desired state
    underlying = MagicMock()
    underlying.entity_id = "switch.the_heater"
    underlying.last_command_sent_datetime = fake_vtherm.now - timedelta(seconds=10)
    underlying.check_and_repair = AsyncMock(return_value=True)
    type(fake_vtherm).all_underlying_entities = PropertyMock(return_value=[underlying])

    manager = FeatureRepairIncorrectStateManager(fake_vtherm, hass)
    manager.post_init({CONF_REPAIR_INCORRECT_STATE: True})
    # Skip the start-up delay
    manager._ready_start_time = datetime.now(timezone.utc) - timedelta(seconds=REPAIR_MIN_DELAY_AFTER_INIT_SEC + 1)

    caplog.set_level(logging.DEBUG, logger=MANAGER_LOGGER)

    # 1. REPAIR_MAX_ATTEMPTS consecutive repairs
    for _ in range(REPAIR_MAX_ATTEMPTS):
        assert await manager.check_and_repair() is True
    assert underlying.check_and_repair.await_count == REPAIR_MAX_ATTEMPTS

    # 2. repairs are paused for REPAIR_MAX_ATTEMPTS - 1 cycles
    for skipped in range(1, REPAIR_MAX_ATTEMPTS):
        caplog.clear()
        assert await manager.check_and_repair() is False
        assert underlying.check_and_repair.await_count == REPAIR_MAX_ATTEMPTS
        pause_records = [r for r in caplog.records if r.name == MANAGER_LOGGER and r.levelno == logging.ERROR]
        assert len(pause_records) == 1
        message = pause_records[0].getMessage()
        assert "paused" in message
        assert f"{skipped}/{REPAIR_MAX_ATTEMPTS - 1}" in message
        assert "Stopped attempting" not in message

    # 3. repairs are retried on the next cycle, without a pause message
    caplog.clear()
    assert await manager.check_and_repair() is True
    assert underlying.check_and_repair.await_count == REPAIR_MAX_ATTEMPTS + 1
    records = [r for r in caplog.records if r.name == MANAGER_LOGGER]
    assert not [r for r in records if r.levelno == logging.ERROR]
    assert any("retrying repairs" in r.getMessage() for r in records)
