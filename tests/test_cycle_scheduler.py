"""Tests for CycleScheduler."""

import time
from datetime import datetime, timedelta, timezone

import pytest
from unittest.mock import DEFAULT, MagicMock, AsyncMock, patch, call
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from vtherm_api.command_receipt import (
    AppliedCommandReceipt,
    CommandAlteration,
    CommandReceiptKind,
    InterfaceCommandReceiptScheduler,
)

from custom_components.versatile_thermostat.cycle_scheduler import CycleScheduler, calculate_cycle_times
from custom_components.versatile_thermostat.cycle_tick_logic import (
    compute_target_state,
    evaluate_need_on,
    evaluate_need_off,
)
from custom_components.versatile_thermostat.external_manager import ExternalManager
from custom_components.versatile_thermostat.valve_command import ValveCommandMixin
from custom_components.versatile_thermostat.underlyings import UnderlyingEntityType
from custom_components.versatile_thermostat.vtherm_hvac_mode import (
    VThermHvacMode_HEAT,
    VThermHvacMode_COOL,
    VThermHvacMode_OFF,
)


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────


def make_underlying(name="R1", active=False, entity_type=UnderlyingEntityType.SWITCH):
    """Create a mock underlying entity.

    Like a real switch, an accepted command updates both the commanded state
    (is_on_part_running) and the observed state (is_device_active). A refused
    turn_on (turn_on.return_value = False) records nothing.
    """
    under = MagicMock()

    def _record(is_on: bool):
        under.is_on_part_running = is_on
        under.is_device_active = is_on

    async def _turn_on():
        if under.turn_on.return_value is not False:
            _record(True)
        return DEFAULT

    async def _turn_off():
        _record(False)
        return DEFAULT

    under.turn_on = AsyncMock(return_value=True, side_effect=_turn_on)
    under.turn_off = AsyncMock(side_effect=_turn_off)
    under.set_valve_open_percent = AsyncMock()
    under.is_device_active = active
    under.is_on_part_running = None
    under.min_activation_delay_sec = 0
    under.min_deactivation_delay_sec = 0
    under.entity_type = entity_type

    # Mock last_change to return a large elapsed time (e.g. 1000 seconds)
    import datetime
    delta_mock = MagicMock()
    delta_mock.total_seconds.return_value = 1000.0
    now_func_mock = MagicMock()
    now_func_mock.__rsub__.return_value = delta_mock
    under.last_change = now_func_mock

    under._should_be_on = False
    under._on_time_sec = 0
    under._off_time_sec = 0
    under._hvac_mode = None
    under.__str__ = lambda self: name
    return under


def make_thermostat():
    """Create a mock thermostat."""
    t = MagicMock()
    t.incremente_energy = MagicMock()
    t.external_manager = ExternalManager(t)
    t.__str__ = lambda self: "MockThermostat"
    return t


def make_hass():
    """Create a mock HomeAssistant instance."""
    return MagicMock(spec=HomeAssistant)


# ─────────────────────────────────────────────
# Tests for CycleScheduler lifecycle
# ─────────────────────────────────────────────


class TestCycleSchedulerLifecycle:
    """Tests for CycleScheduler start_cycle, cancel_cycle, etc."""

    @pytest.mark.parametrize("on_percent", [0.8, 1.0])
    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_refused_start_stops_before_next_underlying(self, mock_call_later, on_percent):
        """An explicit refusal stops the attempt and cleans all current relays."""
        thermostat = make_thermostat()
        underlyings = [make_underlying("R1"), make_underlying("R2"), make_underlying("R3")]
        underlyings[0].turn_on.return_value = False
        scheduler = CycleScheduler(make_hass(), thermostat, underlyings, 600)

        async def collective_off():
            await scheduler.cancel_cycle()
            for underlying in underlyings:
                await underlying.turn_off()

        thermostat.async_underlying_entity_turn_off = AsyncMock(side_effect=collective_off)
        start = AsyncMock()
        receipt = AsyncMock()
        scheduler.register_cycle_start_callback(start)
        scheduler.register_command_receipt_callback(receipt)
        with patch.object(scheduler, "_fire_underlying_power", wraps=scheduler._fire_underlying_power) as power_hook:
            await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True)

        start.assert_awaited_once()
        receipt.assert_awaited_once()
        thermostat.async_underlying_entity_turn_off.assert_awaited_once()
        assert all(under.turn_off.await_count == 1 for under in underlyings)
        assert all(under.turn_on.await_count == 0 for under in underlyings[1:])
        assert not underlyings[0]._should_be_on
        mock_call_later.assert_not_called()
        thermostat.incremente_energy.assert_not_called()
        assert all(args.args[0].value != "cycle_start" for args in power_hook.await_args_list)

    @pytest.mark.parametrize("on_percent", [0.5, 1.0])
    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_command_error_keeps_existing_handling(self, mock_call_later, on_percent):
        """A service exception is not reclassified as an explicit refusal."""
        thermostat = make_thermostat()
        underlying = make_underlying()
        underlying.turn_on.side_effect = RuntimeError("service failed")
        scheduler = CycleScheduler(make_hass(), thermostat, [underlying], 600)

        if on_percent == 1.0:
            with pytest.raises(RuntimeError, match="service failed"):
                await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True)
            mock_call_later.assert_not_called()
        else:
            await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True)
            assert mock_call_later.call_count == 2
        thermostat.async_underlying_entity_turn_off.assert_not_called()

    @pytest.mark.parametrize("on_percent", [0.5, 1.0])
    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cleanup_error_does_not_continue_start(self, mock_call_later, on_percent):
        """A failed cleanup must escape rather than rearming the refused attempt."""
        thermostat = make_thermostat()
        thermostat.async_underlying_entity_turn_off = AsyncMock(side_effect=RuntimeError("cleanup failed"))
        first = make_underlying("R1")
        second = make_underlying("R2")
        first.turn_on.return_value = False
        scheduler = CycleScheduler(make_hass(), thermostat, [first, second], 600)

        with pytest.raises(RuntimeError, match="cleanup failed"):
            await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True)

        second.turn_on.assert_not_awaited()
        mock_call_later.assert_not_called()
        assert not first._should_be_on

    @pytest.mark.parametrize("on_percent", [0.5, 1.0])
    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_none_result_is_not_refusal(self, mock_call_later, on_percent):
        """A historical no-result command still follows the normal schedule."""
        thermostat = make_thermostat()
        underlying = make_underlying()
        underlying.turn_on.return_value = None
        scheduler = CycleScheduler(make_hass(), thermostat, [underlying], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True)

        assert underlying._should_be_on
        assert scheduler._cycle_end_unsub is not None
        assert mock_call_later.call_count == (2 if on_percent < 1 else 1)

    @pytest.mark.parametrize("on_percent", [0.5, 1.0])
    @pytest.mark.parametrize("replace", [True, False])
    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_refusal_does_not_clean_replaced_or_cancelling_cycle(self, mock_call_later, on_percent, replace):
        """Local cleanup cannot cancel a replacement or reenter cancellation."""
        thermostat = make_thermostat()
        thermostat.async_underlying_entity_turn_off = AsyncMock()
        underlying = make_underlying()
        scheduler = CycleScheduler(make_hass(), thermostat, [underlying], 600)

        async def refuse():
            if replace:
                scheduler._states = []
            else:
                scheduler._is_cancelling = True
            return False

        underlying.turn_on.side_effect = refuse
        await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True)
        thermostat.async_underlying_entity_turn_off.assert_not_awaited()
        mock_call_later.assert_not_called()

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_later_tick_refusal_cancels_both_handles_and_stops_all(self, mock_call_later, freezer):
        """A refused later relay cannot leave an earlier one on without a timer."""
        freezer.move_to("2024-01-01T00:00:00Z")
        handles = []

        def register_timer(_hass, delay, callback):
            handle = {"delay": delay, "callback": callback, "active": True}
            handles.append(handle)

            def cancel():
                handle["active"] = False

            return cancel

        mock_call_later.side_effect = register_timer
        thermostat = make_thermostat()
        first = make_underlying("R1")
        second = make_underlying("R2")
        second.turn_on.return_value = False
        scheduler = CycleScheduler(make_hass(), thermostat, [first, second], 600)

        async def collective_off():
            await scheduler.cancel_cycle()
            await first.turn_off()
            await second.turn_off()

        thermostat.async_underlying_entity_turn_off = AsyncMock(side_effect=collective_off)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True)
        assert len([handle for handle in handles if handle["active"]]) == 2
        first.is_device_active = True
        freezer.tick(timedelta(seconds=300))
        tick = next(handle for handle in handles if handle["delay"] == 300)
        tick["active"] = False
        assert await tick["callback"](None) is False

        thermostat.async_underlying_entity_turn_off.assert_awaited_once()
        assert first.turn_off.await_count >= 1
        second.turn_off.assert_awaited_once()
        assert not second._should_be_on
        assert not [handle for handle in handles if handle["active"]]
        thermostat.incremente_energy.assert_not_called()

    @pytest.mark.parametrize("elapsed", [0, 30])
    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_interruption_cancels_undistributed_deadlines(self, mock_call_later, freezer, elapsed):
        """Ordinary OFF cancels distinct timers without crediting or restarting."""
        freezer.move_to("2024-01-01T00:00:00Z")
        handles = []

        def register_timer(_hass, delay, callback):
            handle = {
                "deadline": datetime.now(timezone.utc) + timedelta(seconds=delay),
                "callback": callback,
                "active": True,
            }
            handles.append(handle)

            def cancel():
                handle["active"] = False

            handle["cancel"] = cancel
            return cancel

        mock_call_later.side_effect = register_timer
        thermostat = make_thermostat()
        underlying = make_underlying()
        scheduler = CycleScheduler(make_hass(), thermostat, [underlying], 300)
        cycle_end = AsyncMock()
        scheduler.register_cycle_end_callback(cycle_end)

        async def collective_off():
            await scheduler.cancel_cycle()
            await underlying.turn_off()

        thermostat.async_underlying_entity_turn_off = AsyncMock(side_effect=collective_off)
        with patch.object(scheduler, "start_cycle", wraps=scheduler.start_cycle) as starts:
            await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True)
            assert {handle["cancel"] for handle in handles if handle["active"]} == {
                scheduler._tick_unsub, scheduler._cycle_end_unsub
            }
            assert len(handles) == 2
            freezer.tick(timedelta(seconds=elapsed))
            await thermostat.async_underlying_entity_turn_off()
            underlying.turn_off.assert_awaited_once()
            assert cycle_end.await_count == (1 if elapsed == 30 else 0)
            thermostat.incremente_energy.assert_not_called()
            assert not [handle for handle in handles if handle["active"]]

            freezer.tick(timedelta(seconds=300 - elapsed))
            for handle in handles:
                if handle["active"] and handle["deadline"] <= datetime.now(timezone.utc):
                    handle["active"] = False
                    await handle["callback"](None)
            assert starts.await_count == 1
            assert cycle_end.await_count == (1 if elapsed == 30 else 0)
            thermostat.incremente_energy.assert_not_called()
            assert not [handle for handle in handles if handle["active"]]

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_start_cycle_single_underlying(self, mock_call_later, freezer):
        """Single underlying: turn_on immediately, schedule turn_off and cycle_end."""
        freezer.move_to("2024-01-01T00:00:00Z")
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)

        # R1 should be turned on immediately (offset=0)
        r1.turn_on.assert_called_once()
        assert r1._should_be_on is True

        # Should have scheduled: turn_off at 120s + cycle_end at 600s
        assert mock_call_later.call_count == 2
        delays = [c[0][1] for c in mock_call_later.call_args_list]
        assert 120 in delays  # turn_off
        assert 600 in delays  # cycle_end

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_start_cycle_two_underlyings(self, mock_call_later, freezer):
        """Two underlyings with 50%: R1 on immediately, R2 scheduled at 300s."""
        freezer.move_to("2024-01-01T00:00:00Z")
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        r2 = make_underlying("R2")
        scheduler = CycleScheduler(hass, thermostat, [r1, r2], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True)

        # R1 immediately on (offset=0)
        r1.turn_on.assert_called_once()
        assert r1._should_be_on is True

        # R2 not turned on immediately (offset=300)
        r2.turn_on.assert_not_called()

        # Scheduled action: R1_off at 300s, master cycle evaluation at 600s
        # Note: R2 turn_on will be evaluated dynamically as time advances.
        assert mock_call_later.call_count == 2

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_hvac_off_turns_off_all(self, mock_call_later):
        """HVAC_OFF: all underlyings turned off, cycle scheduled for re-evaluation."""
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1", active=True)
        r2 = make_underlying("R2", active=True)
        scheduler = CycleScheduler(hass, thermostat, [r1, r2], 600)

        await scheduler.start_cycle(VThermHvacMode_OFF, 0.0, force=True)

        r1.turn_off.assert_called_once()
        r2.turn_off.assert_called_once()
        assert r1._should_be_on is False
        assert r2._should_be_on is False
        # Only cycle_end scheduled
        assert mock_call_later.call_count == 1

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_zero_on_time_turns_off_all(self, mock_call_later):
        """on_time=0: all underlyings turned off."""
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1", active=True)
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.0, force=True)

        r1.turn_off.assert_called_once()
        assert r1._should_be_on is False

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_zero_on_time_turns_off_unobserved_on_command(self, mock_call_later):
        """A zero-percent cycle turns off a switch before its ON state is observed."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying()
        r1.is_on_part_running = False
        r1.turn_on.side_effect = lambda: setattr(r1, "is_on_part_running", True)
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True)
        assert r1.is_device_active is False
        assert r1.is_on_part_running is True

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.0, force=True)

        r1.turn_off.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_full_power_all_on_immediately(self, mock_call_later):
        """100% power: all underlyings turned on immediately."""
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        r2 = make_underlying("R2")
        scheduler = CycleScheduler(hass, thermostat, [r1, r2], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 1.0, force=True)

        # Both turned on immediately (offsets = [0, 0])
        r1.turn_on.assert_called_once()
        r2.turn_on.assert_called_once()
        assert r1._should_be_on is True
        assert r2._should_be_on is True
        # Only cycle_end scheduled (no turn_off since end >= cycle_duration)
        assert mock_call_later.call_count == 1

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cancel_cycle(self, mock_call_later):
        """cancel_cycle cancels all scheduled actions."""
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)
        assert scheduler.is_cycle_running is True

        await scheduler.cancel_cycle()
        assert mock_cancel.call_count == 2  # turn_off + cycle_end
        assert scheduler.is_cycle_running is False

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_no_restart_without_force(self, mock_call_later):
        """Without force=True, a running cycle is not restarted."""
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)
        first_call_count = mock_call_later.call_count

        # Try to start again without force
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=False)

        # No additional calls - cycle was not restarted
        assert mock_call_later.call_count == first_call_count

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_force_restart_cancels_previous(self, mock_call_later):
        """force=True cancels previous cycle and starts new one."""
        mock_cancel = MagicMock()
        mock_call_later.return_value = mock_cancel

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)
        initial_calls = mock_call_later.call_count

        # Force restart
        r1.turn_on.reset_mock()
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True)

        # Previous cancel functions were called
        assert mock_cancel.call_count >= initial_calls
        # The new cycle starts in R1's ON part: R1 is still commanded ON, so no command is sent again
        r1.turn_on.assert_not_called()
        assert r1.is_on_part_running is True
        assert scheduler._current_on_percent == 0.5
        assert mock_call_later.call_count > initial_calls  # the new cycle was scheduled


# ─────────────────────────────────────────────
# Tests for callbacks
# ─────────────────────────────────────────────


class TestCycleSchedulerCallbacks:
    """Tests for cycle start/end callbacks."""

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cycle_start_callback_fired(self, mock_call_later):
        """Cycle start callbacks are fired at the beginning of start_cycle."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        cb = AsyncMock()
        scheduler.register_cycle_start_callback(cb)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)

        cb.assert_called_once_with(
            on_time_sec=120,
            off_time_sec=480,
            on_percent=0.2,
            hvac_mode=VThermHvacMode_HEAT,
        )

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cycle_end_callback_fired(self, mock_call_later):
        """Cycle end callbacks are fired at master cycle end via cancel_cycle."""
        import time as _time
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1", active=False)
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        cb_end = AsyncMock()
        scheduler.register_cycle_end_callback(cb_end)

        # Simulate a running cycle that is about to end naturally
        scheduler._current_on_time_sec = 120
        scheduler._current_off_time_sec = 480
        scheduler._current_on_percent = 0.2
        scheduler._current_hvac_mode = VThermHvacMode_HEAT
        scheduler._cycle_duration_sec = 600
        scheduler._cycle_end_unsub = MagicMock()
        # Simulate 300s of elapsed time so cancel_cycle fires the callback
        scheduler._cycle_start_time = _time.time() - 300

        await scheduler._on_master_cycle_end(None)

        cb_end.assert_called_once()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("entity_type", "expected_class"),
        [
            (UnderlyingEntityType.VALVE, "thermostat_over_valve"),
            (UnderlyingEntityType.VALVE_REGULATION, "thermostat_over_climate_valve"),
        ],
    )
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cycle_end_callback_fired_in_valve_mode(
        self,
        mock_call_later,
        entity_type,
        expected_class,
    ):
        """Valve-based schedulers must keep cycle callbacks active for SmartPI."""
        import time as _time

        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        valve = make_underlying("V1", active=False, entity_type=entity_type)
        scheduler = CycleScheduler(hass, thermostat, [valve], 600)

        assert scheduler.is_valve_mode is True, expected_class

        cb_end = AsyncMock()
        scheduler.register_cycle_end_callback(cb_end)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.4, force=True)

        valve.set_valve_open_percent.assert_awaited_once()
        assert scheduler.is_cycle_running is True
        assert mock_call_later.call_count == 1
        assert mock_call_later.call_args_list[0][0][1] == 600

        scheduler._cycle_start_time = _time.time() - 300
        await scheduler.cancel_cycle()

        cb_end.assert_awaited_once()
        kwargs = cb_end.await_args.kwargs
        assert kwargs["e_eff"] == pytest.approx(0.4)
        assert kwargs["elapsed_ratio"] == pytest.approx(0.5, rel=1e-4)
        assert kwargs["cycle_duration_min"] == pytest.approx(10.0)

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_apply_valve_update_keeps_current_cycle_callbacks_stable(
        self,
        mock_call_later,
    ):
        """A deferred valve recompute must not emit a new cycle start callback."""
        import time as _time

        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        valve = make_underlying("V1", active=False, entity_type=UnderlyingEntityType.VALVE)
        scheduler = CycleScheduler(hass, thermostat, [valve], 600)

        cb_start = AsyncMock()
        scheduler.register_cycle_start_callback(cb_start)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)

        cb_start.assert_awaited_once()
        valve.set_valve_open_percent.assert_awaited_once()

        cb_start.reset_mock()
        valve.set_valve_open_percent.reset_mock()
        scheduler._cycle_start_time = _time.time() - 300

        await scheduler.apply_valve_update(VThermHvacMode_HEAT, 0.6)

        cb_start.assert_not_awaited()
        valve.set_valve_open_percent.assert_awaited_once()
        assert len(scheduler._valve_cycle_trace) == 2
        assert scheduler._valve_cycle_trace[0] == (0.0, 0.2)
        assert scheduler._valve_cycle_trace[1][0] == pytest.approx(300.0, rel=1e-4)
        assert scheduler._valve_cycle_trace[1][1] == pytest.approx(0.6)

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_valve_cycle_uses_command_retained_by_thermostat(
        self,
        mock_call_later,
    ):
        """Valve updates must send and trace the thermostat-retained command."""
        mock_call_later.return_value = MagicMock()

        class ValveThermostat:
            """Minimal thermostat exposing the over-valve command contract."""

            def __init__(self):
                self.valve_open_percent = 0
                self.calls = []
                self._on_time_sec = 0
                self._off_time_sec = 0
                self.external_manager = ExternalManager(self)

            def apply_valve_command_percent(self, on_percent, force=False):
                self.calls.append((on_percent, force))
                self.valve_open_percent = round(on_percent * 100)
                return self.valve_open_percent / 100.0

            def __str__(self):
                return "ValveThermostat"

        hass = make_hass()
        thermostat = ValveThermostat()
        valve = make_underlying("V1", active=False, entity_type=UnderlyingEntityType.VALVE)
        scheduler = CycleScheduler(hass, thermostat, [valve], 600)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.234, force=True)

        assert thermostat.valve_open_percent == 23
        assert thermostat.calls == [(0.234, True)]
        assert scheduler._active_on_percent == pytest.approx(0.23)
        assert scheduler._valve_cycle_trace == [(0.0, 0.23)]

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.678, force=False)

        assert thermostat.valve_open_percent == 68
        assert thermostat.calls == [(0.234, True), (0.678, False)]
        assert scheduler._active_on_percent == pytest.approx(0.68)
        assert scheduler._valve_cycle_trace[-1][1] == pytest.approx(0.68)
        assert valve.set_valve_open_percent.await_count == 2

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.time.time")
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_valve_mid_cycle_update_contributes_to_realized_power(
        self,
        mock_call_later,
        mock_time,
    ):
        """Valve e_eff must reflect the real average of applied mid-cycle commands."""
        mock_call_later.return_value = MagicMock()
        mock_time.side_effect = [1000.0, 1300.0, 1600.0]

        hass = make_hass()
        thermostat = make_thermostat()
        valve = make_underlying("V1", active=False, entity_type=UnderlyingEntityType.VALVE)
        scheduler = CycleScheduler(hass, thermostat, [valve], 600)

        cb_end = AsyncMock()
        scheduler.register_cycle_end_callback(cb_end)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.6, force=False)
        await scheduler.cancel_cycle()

        assert valve.set_valve_open_percent.await_count == 2
        assert scheduler._valve_cycle_trace == []

        cb_end.assert_awaited_once()
        kwargs = cb_end.await_args.kwargs
        assert kwargs["e_eff"] == pytest.approx(0.4)
        assert kwargs["elapsed_ratio"] == pytest.approx(1.0)
        assert kwargs["cycle_duration_min"] == pytest.approx(10.0)

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_callback_error_does_not_break_cycle(self, mock_call_later):
        """An error in a callback should not prevent the cycle from starting."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)

        failing_cb = AsyncMock(side_effect=RuntimeError("test error"))
        scheduler.register_cycle_start_callback(failing_cb)

        # Should not raise
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True)

        # R1 still turned on despite callback error
        r1.turn_on.assert_called_once()


# ─────────────────────────────────────────────
# Tests for master cycle end behavior
# ─────────────────────────────────────────────


class TestMasterCycleEnd:
    """Tests for _on_master_cycle_end behavior."""

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cycle_end_does_not_turn_off_underlyings(self, mock_call_later):
        """At cycle end, underlyings are NOT turned off. The next cycle's tick handles state."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1", active=True)
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)
        scheduler._current_on_time_sec = 300  # < 600
        scheduler._current_off_time_sec = 300
        scheduler._current_on_percent = 0.5
        scheduler._current_hvac_mode = VThermHvacMode_HEAT
        scheduler._cycle_end_unsub = MagicMock()

        await scheduler._on_master_cycle_end(None)

        r1.turn_off.assert_not_called()
        thermostat.incremente_energy.assert_called_once()

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cycle_end_full_power_no_turn_off(self, mock_call_later):
        """At cycle end with 100% power, underlyings are NOT turned off."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1", active=True)
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)
        scheduler._current_on_time_sec = 600  # == cycle_duration
        scheduler._current_off_time_sec = 0
        scheduler._current_on_percent = 1.0
        scheduler._current_hvac_mode = VThermHvacMode_HEAT
        scheduler._cycle_end_unsub = MagicMock()

        await scheduler._on_master_cycle_end(None)

        r1.turn_off.assert_not_called()
        thermostat.incremente_energy.assert_called_once()

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cycle_end_increments_energy(self, mock_call_later):
        """Energy is incremented at cycle end."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1", active=False)
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)
        scheduler._current_on_time_sec = 120
        scheduler._current_off_time_sec = 480
        scheduler._current_on_percent = 0.2
        scheduler._current_hvac_mode = VThermHvacMode_HEAT
        scheduler._cycle_end_unsub = MagicMock()

        await scheduler._on_master_cycle_end(None)

        thermostat.incremente_energy.assert_called_once()

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_cycle_end_restarts_cycle(self, mock_call_later):
        """Master cycle end restarts the cycle with same parameters."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1", active=False)
        scheduler = CycleScheduler(hass, thermostat, [r1], 600)
        scheduler._current_on_time_sec = 120
        scheduler._current_off_time_sec = 480
        scheduler._current_on_percent = 0.2
        scheduler._current_hvac_mode = VThermHvacMode_HEAT
        scheduler._cycle_end_unsub = MagicMock()

        await scheduler._on_master_cycle_end(None)

        # Should have scheduled new actions (turn_off + cycle_end for restarted cycle)
        assert mock_call_later.call_count >= 2


# ─────────────────────────────────────────────
# Tests for underlying state updates
# ─────────────────────────────────────────────


class TestUnderlyingStateUpdates:
    """Tests that the scheduler properly updates underlying state."""

    @pytest.mark.asyncio
    @patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later")
    async def test_underlying_times_updated(self, mock_call_later):
        """start_cycle updates _on_time_sec, _off_time_sec, _hvac_mode on underlyings."""
        mock_call_later.return_value = MagicMock()

        hass = make_hass()
        thermostat = make_thermostat()
        r1 = make_underlying("R1")
        r2 = make_underlying("R2")
        scheduler = CycleScheduler(hass, thermostat, [r1, r2], 600)

        await scheduler.start_cycle(VThermHvacMode_COOL, 0.3, force=True)

        assert r1._on_time_sec == 180
        assert r1._off_time_sec == 420
        assert r1._hvac_mode == VThermHvacMode_COOL
        assert r2._on_time_sec == 180
        assert r2._off_time_sec == 420
        assert r2._hvac_mode == VThermHvacMode_COOL


# ─────────────────────────────────────────────
# Tests for applied-command receipts
# ─────────────────────────────────────────────


class FakeValveThermostat(ValveCommandMixin):
    """Minimal valve thermostat using the real valve command filter."""

    def __init__(self, dpercent: int = 0, period_min: int = 0):
        self._valve_open_percent = None
        self._last_calculation_timestamp = None
        self._auto_regulation_dpercent = dpercent
        self._auto_regulation_period_min = period_min
        self._on_time_sec = 0
        self._off_time_sec = 0
        self.is_sleeping = False
        self.now = datetime(2024, 1, 1, tzinfo=timezone.utc)
        self.recalculate_later_calls = 0
        self.external_manager = ExternalManager(self)

    @property
    def valve_open_percent(self) -> int:
        return self._valve_open_percent or 0

    def do_recalculate_later(self):
        self.recalculate_later_calls += 1

    def update_custom_attributes(self):
        pass

    def async_write_ha_state(self):
        pass

    def incremente_energy(self):
        pass

    def __str__(self):
        return "FakeValveThermostat"


def record_receipts(scheduler: CycleScheduler, events: list | None = None) -> list[AppliedCommandReceipt]:
    """Register a receipt callback storing every receipt (and an event marker)."""
    receipts: list[AppliedCommandReceipt] = []

    async def on_receipt(receipt: AppliedCommandReceipt):
        receipts.append(receipt)
        if events is not None:
            events.append("receipt")

    scheduler.register_command_receipt_callback(on_receipt)
    return receipts


async def end_master_cycle(scheduler: CycleScheduler):
    """Run the master cycle end as if the full cycle had elapsed."""
    scheduler._cycle_start_time -= scheduler._cycle_duration_sec
    await scheduler._on_master_cycle_end(None)


VALVE_ENTITY_TYPES = pytest.mark.parametrize(
    "entity_type",
    [UnderlyingEntityType.VALVE, UnderlyingEntityType.VALVE_REGULATION],
    ids=["over_valve", "over_climate_valve"],
)


@patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later", return_value=MagicMock())
class TestCommandReceipts:
    """Tests for the AppliedCommandReceipt emission (vtherm_api command receipt contract)."""

    async def test_scheduler_implements_receipt_protocol(self, _mock_call_later):
        """The scheduler satisfies the optional receipt protocol of vtherm_api."""
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [make_underlying("R1")], 600)
        assert isinstance(scheduler, InterfaceCommandReceiptScheduler)
        assert scheduler.is_valve_mode is False

    async def test_switch_cycle_start_receipt(self, _mock_call_later):
        """A switch cycle start emits CYCLE_START after the start callbacks and before the actuation."""
        events: list = []
        r1 = make_underlying("R1")
        r1.turn_on = AsyncMock(side_effect=lambda: events.append("turn_on"))
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [r1], 600)

        async def on_start(**_kwargs):
            events.append("start")

        scheduler.register_cycle_start_callback(on_start)
        receipts = record_receipts(scheduler, events)

        before = time.monotonic()
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.234, force=True, request_id=7)

        assert events == ["start", "receipt", "turn_on"]
        assert len(receipts) == 1
        receipt = receipts[0]
        assert receipt.kind == CommandReceiptKind.CYCLE_START
        assert receipt.request_id == 7
        assert receipt.hvac_mode == "heat"
        assert receipt.requested_on_percent == pytest.approx(0.234)
        assert receipt.on_time_sec == 140
        assert receipt.off_time_sec == 459
        assert receipt.applied_on_percent == pytest.approx(140 / 600)
        assert receipt.cycle_duration_sec == 600
        assert before <= receipt.cycle_start_monotonic <= receipt.monotonic
        assert receipt.is_repeat is False
        assert receipt.alterations == frozenset()

    async def test_switch_repeat_keeps_request_id(self, _mock_call_later):
        """The automatic restart emits CYCLE_START with is_repeat and the same request."""
        events: list = []
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [make_underlying("R1")], 600)

        async def on_end(**_kwargs):
            events.append("end")

        async def on_start(**_kwargs):
            events.append("start")

        scheduler.register_cycle_end_callback(on_end)
        scheduler.register_cycle_start_callback(on_start)
        receipts = record_receipts(scheduler, events)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.234, force=True, request_id=7)
        events.clear()
        await end_master_cycle(scheduler)

        assert events == ["end", "start", "receipt"]
        assert len(receipts) == 2
        repeat = receipts[1]
        assert repeat.kind == CommandReceiptKind.CYCLE_START
        assert repeat.request_id == 7
        assert repeat.is_repeat is True
        assert repeat.requested_on_percent == pytest.approx(0.234)
        assert repeat.applied_on_percent == pytest.approx(140 / 600)
        assert repeat.cycle_start_monotonic >= receipts[0].cycle_start_monotonic

    async def test_switch_pending_request_receipt_at_next_cycle(self, _mock_call_later):
        """A request stored as pending emits no receipt until the next cycle applies it."""
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [make_underlying("R1")], 600)
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True, request_id=1)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.3, False, request_id=2)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.4, False, request_id=3)

        assert [r.request_id for r in receipts] == [1]

        await end_master_cycle(scheduler)

        assert [r.request_id for r in receipts] == [1, 3]
        assert receipts[1].is_repeat is True
        assert receipts[1].requested_on_percent == pytest.approx(0.4)
        assert receipts[1].applied_on_percent == pytest.approx(0.4)

    @pytest.mark.parametrize(
        ("on_percent", "expected_applied"),
        [(0.05, 0.0), (0.95, 1.0)],
        ids=["min_activation", "min_deactivation"],
    )
    async def test_switch_min_on_off_alteration_is_sticky(self, _mock_call_later, on_percent, expected_applied):
        """Min on/off delays flag MIN_ON_OFF, kept by the automatic restart."""
        scheduler = CycleScheduler(
            make_hass(),
            make_thermostat(),
            [make_underlying("R1")],
            600,
            min_activation_delay=60,
            min_deactivation_delay=60,
        )
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True, request_id=3)
        await end_master_cycle(scheduler)

        assert len(receipts) == 2
        for receipt in receipts:
            assert receipt.request_id == 3
            assert receipt.alterations == frozenset({CommandAlteration.MIN_ON_OFF})
            assert receipt.requested_on_percent == pytest.approx(on_percent)
            assert receipt.applied_on_percent == pytest.approx(expected_applied)
        assert receipts[1].is_repeat is True

        # A later request without alteration starts clean
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True, request_id=4)
        assert receipts[-1].alterations == frozenset()

    async def test_untagged_request_receipt(self, _mock_call_later):
        """A positional call without request_id (TPI) emits receipts with request_id None."""
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [make_underlying("R1")], 600)
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, True)

        assert len(receipts) == 1
        assert receipts[0].request_id is None
        assert receipts[0].kind == CommandReceiptKind.CYCLE_START

    async def test_idle_cycle_kept_with_other_request_id(self, mock_call_later):
        """request_id does not take part in the idle cycle comparison."""
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [r1], 600)
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.0, force=True, request_id=1)
        call_count = mock_call_later.call_count
        cycle_start_monotonic = scheduler._cycle_start_monotonic

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.0, False, request_id=2)

        assert mock_call_later.call_count == call_count
        assert scheduler._cycle_start_monotonic == cycle_start_monotonic
        assert [r.request_id for r in receipts] == [1]

        await end_master_cycle(scheduler)
        assert [r.request_id for r in receipts] == [1, 2]

    async def test_no_receipt_callback_keeps_behaviour(self, mock_call_later):
        """Without receipt callback, no receipt is built and the cycle behaves the same."""

        async def run(with_receipts: bool):
            mock_call_later.reset_mock()
            r1 = make_underlying("R1")
            r2 = make_underlying("R2")
            start_cb = AsyncMock()
            end_cb = AsyncMock()
            scheduler = CycleScheduler(make_hass(), make_thermostat(), [r1, r2], 600, 30, 30)
            scheduler.register_cycle_start_callback(start_cb)
            scheduler.register_cycle_end_callback(end_cb)
            if with_receipts:
                record_receipts(scheduler)
            await scheduler.start_cycle(VThermHvacMode_HEAT, 0.3, True)
            await scheduler.start_cycle(VThermHvacMode_HEAT, 0.6, False, request_id=1)
            await end_master_cycle(scheduler)
            await scheduler.start_cycle(VThermHvacMode_HEAT, 0.02, force=True, request_id=2)
            return (
                start_cb.await_args_list,
                [c.kwargs["elapsed_ratio"] for c in end_cb.await_args_list],
                [c.args[1] for c in mock_call_later.call_args_list],
                r1.turn_on.await_count,
                r1.turn_off.await_count,
                r2.turn_on.await_count,
                (scheduler._current_hvac_mode, scheduler._current_on_time_sec, scheduler._current_on_percent),
                (scheduler._active_hvac_mode, scheduler._active_on_time_sec, scheduler._active_on_percent),
            )

        with patch("custom_components.versatile_thermostat.cycle_scheduler.AppliedCommandReceipt") as mock_receipt:
            without_receipts = await run(with_receipts=False)
            mock_receipt.assert_not_called()

        assert await run(with_receipts=True) == without_receipts

    async def test_receipt_callback_exception_is_isolated(self, _mock_call_later):
        """An exception in a receipt callback is logged and does not break the cycle."""
        r1 = make_underlying("R1")
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [r1], 600)
        failing_cb = AsyncMock(side_effect=RuntimeError("test error"))
        scheduler.register_command_receipt_callback(failing_cb)
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True, request_id=1)

        failing_cb.assert_awaited_once()
        assert len(receipts) == 1
        r1.turn_on.assert_called_once()
        assert scheduler.is_cycle_running is True

    async def test_unregister_receipt_callback(self, _mock_call_later):
        """The function returned by the registration removes the callback."""
        scheduler = CycleScheduler(make_hass(), make_thermostat(), [make_underlying("R1")], 600)
        cb = AsyncMock()
        remove = scheduler.register_command_receipt_callback(cb)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True, request_id=1)
        cb.assert_awaited_once()

        remove()
        remove()  # removing twice is harmless
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.4, force=True, request_id=2)
        cb.assert_awaited_once()

    @VALVE_ENTITY_TYPES
    async def test_valve_cycle_start_and_running_updates(self, _mock_call_later, entity_type):
        """Valve: CYCLE_START with the retained value, then one UPDATE per running-cycle start_cycle."""
        events: list = []
        thermostat = FakeValveThermostat()
        valve = make_underlying("V1", entity_type=entity_type)
        valve.set_valve_open_percent = AsyncMock(side_effect=lambda: events.append("valve"))
        scheduler = CycleScheduler(make_hass(), thermostat, [valve], 600)

        async def on_start(**_kwargs):
            events.append("start")

        scheduler.register_cycle_start_callback(on_start)
        receipts = record_receipts(scheduler, events)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.234, force=True, request_id=1)

        assert events == ["start", "receipt", "valve"]
        start = receipts[0]
        assert start.kind == CommandReceiptKind.CYCLE_START
        assert start.requested_on_percent == pytest.approx(0.234)
        assert start.applied_on_percent == pytest.approx(0.23)
        assert start.alterations == frozenset()

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.678, False, request_id=2)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.678, False, request_id=3)

        assert [(r.kind, r.request_id) for r in receipts] == [
            (CommandReceiptKind.CYCLE_START, 1),
            (CommandReceiptKind.UPDATE, 2),
            (CommandReceiptKind.UPDATE, 3),
        ]
        for update in receipts[1:]:
            assert update.applied_on_percent == pytest.approx(0.68)
            assert update.requested_on_percent == pytest.approx(0.678)
            assert update.alterations == frozenset()
            assert update.is_repeat is False
            assert update.cycle_start_monotonic == start.cycle_start_monotonic

    @VALVE_ENTITY_TYPES
    async def test_valve_retained_by_dpercent_is_sticky(self, _mock_call_later, entity_type):
        """A valve held back by dpercent flags VALVE_RETAINED, kept by the automatic restart."""
        thermostat = FakeValveThermostat(dpercent=5)
        scheduler = CycleScheduler(make_hass(), thermostat, [make_underlying("V1", entity_type=entity_type)], 600)
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.40, force=True, request_id=1)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.43, False, request_id=2)

        update = receipts[1]
        assert update.kind == CommandReceiptKind.UPDATE
        assert update.request_id == 2
        assert update.requested_on_percent == pytest.approx(0.43)
        assert update.applied_on_percent == pytest.approx(0.40)
        assert update.alterations == frozenset({CommandAlteration.VALVE_RETAINED})

        await end_master_cycle(scheduler)

        repeat = receipts[2]
        assert repeat.kind == CommandReceiptKind.CYCLE_START
        assert repeat.is_repeat is True
        assert repeat.request_id == 2
        assert repeat.requested_on_percent == pytest.approx(0.43)
        assert repeat.applied_on_percent == pytest.approx(0.40)
        assert repeat.alterations == frozenset({CommandAlteration.VALVE_RETAINED})

    @VALVE_ENTITY_TYPES
    async def test_valve_deferred_update_receipt(self, _mock_call_later, entity_type):
        """apply_valve_update emits an UPDATE without request_id, inside and outside a cycle."""
        thermostat = FakeValveThermostat()
        scheduler = CycleScheduler(make_hass(), thermostat, [make_underlying("V1", entity_type=entity_type)], 600)
        start_cb = AsyncMock()
        scheduler.register_cycle_start_callback(start_cb)
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.2, force=True, request_id=1)
        await scheduler.apply_valve_update(VThermHvacMode_HEAT, 0.6)

        start_cb.assert_awaited_once()
        update = receipts[1]
        assert update.kind == CommandReceiptKind.UPDATE
        assert update.request_id is None
        assert update.applied_on_percent == pytest.approx(0.6)
        assert update.cycle_start_monotonic == receipts[0].cycle_start_monotonic

        await scheduler.cancel_cycle()
        await scheduler.apply_valve_update(VThermHvacMode_HEAT, 0.3)

        outside = receipts[2]
        assert outside.kind == CommandReceiptKind.UPDATE
        assert outside.request_id is None
        assert outside.applied_on_percent == pytest.approx(0.3)
        assert outside.cycle_start_monotonic is None

    async def test_no_receipt_while_inhibited(self, _mock_call_later):
        """The inhibition gate drops the commands: no receipt for a command that is not applied."""
        thermostat = make_thermostat()
        thermostat.is_inhibited = True
        scheduler = CycleScheduler(make_hass(), thermostat, [make_underlying("R1")], 600)
        receipts = record_receipts(scheduler)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True, request_id=1)
        assert receipts == []

        # The exit reconciliation runs once the thermostat is no longer inhibited
        thermostat.is_inhibited = False
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True, request_id=2)
        assert [receipt.request_id for receipt in receipts] == [2]


# ─────────────────────────────────────────────
# Tests for durations equal to the minimum delays
# ─────────────────────────────────────────────


def make_timed_relay(last_change_ago: float, active: bool = False):
    """Build a relay whose commands update its state and its last change, like a real switch."""
    relay = make_underlying("R1", active=active)
    relay.last_change = dt_util.utcnow() - timedelta(seconds=last_change_ago)

    async def _turn_on():
        relay.is_on_part_running = True
        relay.is_device_active = True
        relay.last_change = dt_util.utcnow()
        return True

    async def _turn_off():
        relay.is_on_part_running = False
        relay.is_device_active = False
        relay.last_change = dt_util.utcnow()

    relay.turn_on.side_effect = _turn_on
    relay.turn_off.side_effect = _turn_off
    return relay


def test_reachable_minimum_duration_grid():
    """Published phases remain executable across two-decimal cycle requests."""
    for cycle_min in range(5, 181):
        cycle_sec = cycle_min * 60
        for percent in range(1, 100):
            on_percent = percent / 100
            for turn_on in (True, False):
                minimum = round((percent if turn_on else 100 - percent) * cycle_sec / 100)
                on_sec, off_sec, forced = calculate_cycle_times(
                    on_percent, cycle_min, minimum if turn_on else 0, 0 if turn_on else minimum,
                )
                assert forced is False, (cycle_min, percent, turn_on)
                assert (on_sec if turn_on else off_sec) >= minimum
                rebuilt_on = cycle_sec * (on_sec / cycle_sec)
                target, _, duration = compute_target_state(
                    0, rebuilt_on, 0 if turn_on else rebuilt_on, cycle_sec,
                )
                assert target is turn_on
                if turn_on:
                    action = evaluate_need_on(cycle_sec, duration, 0, minimum, 0, 0)[0]
                    assert action == 'turn_on', (cycle_min, percent)
                else:
                    action = evaluate_need_off(cycle_sec, duration, 0, minimum, rebuilt_on, rebuilt_on)[0]
                    assert action == 'turn_off', (cycle_min, percent)


@patch("custom_components.versatile_thermostat.cycle_scheduler.async_call_later", return_value=MagicMock())
class TestMinimumDurationEquality:
    """A duration equal to the minimum ON or OFF delay is executed."""

    @pytest.mark.parametrize("delay_sec", [0.005, 0.020, 0.100])
    @pytest.mark.parametrize("turn_on", [True, False])
    async def test_late_tick_at_minimum(self, _mock_call_later, freezer, delay_sec, turn_on):
        """Late ticks execute ON at a nonzero offset and OFF at their phase minimum."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relays = [make_timed_relay(100000) for _ in range(2 if turn_on else 1)]
        scheduler = CycleScheduler(
            make_hass(), make_thermostat(), relays, 7200,
            min_activation_delay=1800, min_deactivation_delay=1800,
        )
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.25 if turn_on else 0.75, force=True)

        relay = relays[-1]
        if turn_on:
            assert scheduler._states[-1].on_t == 3600
            relay.turn_on.assert_not_awaited()
        else:
            relay.turn_on.assert_awaited_once()

        freezer.tick(timedelta(seconds=(3600 if turn_on else 5400) + delay_sec))
        await scheduler._tick()

        if turn_on:
            relay.turn_on.assert_awaited_once()
        else:
            relay.turn_off.assert_awaited_once()
        assert relay.is_device_active is turn_on

    async def test_published_on_time_not_below_min(self, _mock_call_later):
        """An ON duration accepted at second precision is published at its minimum."""
        # 145 min cycle at 69 % rebuilds 6002.999999999999 s for a 6003 s minimum.
        on_sec, off_sec, forced = calculate_cycle_times(0.69, 145, 6003, 0)
        assert on_sec == 6003
        assert off_sec == 8700 - 6003
        assert forced is False

    async def test_published_off_time_not_below_min(self, _mock_call_later):
        """An OFF duration accepted at second precision is published at its minimum."""
        # 150 min cycle at 56 % rebuilds 3959.999999999999 s for a 3960 s minimum.
        on_sec, off_sec, forced = calculate_cycle_times(0.56, 150, 0, 3960)
        assert off_sec == 3960
        assert on_sec == 9000 - 3960
        assert forced is False

    async def test_switch_on_at_equality(self, _mock_call_later, freezer):
        """A 25 % cycle whose ON duration equals min_activation_delay turns the relay on."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relay = make_timed_relay(100000)
        thermostat = make_thermostat()
        scheduler = CycleScheduler(
            make_hass(), thermostat, [relay], 7200,
            min_activation_delay=1800, min_deactivation_delay=1800,
        )
        started = AsyncMock()
        scheduler.register_cycle_start_callback(started)

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.25, force=True)

        assert thermostat._on_time_sec == 1800
        assert thermostat._off_time_sec == 5400
        started.assert_awaited_once_with(
            on_time_sec=1800, off_time_sec=5400, on_percent=0.25, hvac_mode=VThermHvacMode_HEAT,
        )
        relay.turn_on.assert_awaited_once()
        assert relay.is_device_active is True
        assert scheduler._states[0].on_t == pytest.approx(0)
        assert scheduler._states[0].off_t == pytest.approx(1800)

        freezer.tick(1799)
        await scheduler._tick()
        assert relay.is_device_active is True
        relay.turn_off.assert_not_awaited()
        freezer.tick(1)
        await scheduler._tick()
        relay.turn_off.assert_awaited_once()

    async def test_switch_off_at_equality(self, _mock_call_later, freezer):
        """A 75 % cycle whose OFF duration equals min_deactivation_delay turns the relay off."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relay = make_timed_relay(100000)
        scheduler = CycleScheduler(
            make_hass(), make_thermostat(), [relay], 7200,
            min_activation_delay=1800, min_deactivation_delay=1800,
        )

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.75, force=True)
        relay.turn_on.assert_awaited_once()

        freezer.tick(5400)
        await scheduler._tick()

        relay.turn_off.assert_awaited_once()
        assert relay.is_device_active is False

    @pytest.mark.parametrize("missing_sec", [0.005, 0.1])
    @pytest.mark.parametrize("turn_on", [True, False])
    async def test_elapsed_duration_guard_is_strict(self, _mock_call_later, freezer, missing_sec, turn_on):
        """A sufficient phase cannot override a slightly insufficient elapsed time."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relays = [make_timed_relay(1800 - missing_sec)] if turn_on else [
            make_timed_relay(100000), make_timed_relay(100000),
        ]
        scheduler = CycleScheduler(
            make_hass(), make_thermostat(), relays, 7200,
            min_activation_delay=1800, min_deactivation_delay=1800,
        )
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.25, force=True)
        relay = relays[-1]
        if turn_on:
            relay.turn_on.assert_not_awaited()
            assert relay.is_device_active is False
        else:
            freezer.tick(timedelta(seconds=3600 + missing_sec))
            await scheduler._tick()
            relay.turn_on.assert_awaited_once()
            freezer.tick(timedelta(seconds=1800 - missing_sec))
            await scheduler._tick()
            relay.turn_off.assert_not_awaited()
            assert relay.is_device_active is True

    @pytest.mark.parametrize("last_change_ago", [1200, 1799.995])
    async def test_postponed_on_at_equality_keeps_duration(self, _mock_call_later, freezer, last_change_ago):
        """Postponing an ON phase at its minimum moves both ends equally."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relay = make_timed_relay(last_change_ago)
        scheduler = CycleScheduler(
            make_hass(), make_thermostat(), [relay], 7200,
            min_activation_delay=1800, min_deactivation_delay=1800,
        )
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.25, force=True)

        relay.turn_on.assert_not_awaited()
        state = scheduler._states[0]
        delay = 1800 - last_change_ago
        assert state.on_t == pytest.approx(delay)
        assert state.off_t == pytest.approx(delay + 1800)
        assert state.off_t - state.on_t == pytest.approx(1800)
        assert scheduler._penalty == 0

        freezer.tick(timedelta(seconds=max(0.1, delay)))
        await scheduler._tick()
        relay.turn_on.assert_awaited_once()

    @pytest.mark.parametrize("turn_on", [True, False])
    async def test_insufficient_1728_seconds_is_rejected(self, _mock_call_later, freezer, turn_on):
        """A 1728-second phase remains insufficient for an 1800-second minimum."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relay = make_timed_relay(100000)
        thermostat = make_thermostat()
        scheduler = CycleScheduler(
            make_hass(), thermostat, [relay], 7200,
            min_activation_delay=1800, min_deactivation_delay=1800,
        )
        on_percent = 0.24 if turn_on else 0.76
        assert calculate_cycle_times(on_percent, 120, 1800, 1800) == (
            (0, 7200, True) if turn_on else (7200, 0, True)
        )
        await scheduler.start_cycle(VThermHvacMode_HEAT, on_percent, force=True)
        freezer.tick(5472)
        await scheduler._tick()

        if turn_on:
            assert thermostat._on_time_sec == 0
            relay.turn_on.assert_not_awaited()
        else:
            assert thermostat._off_time_sec == 0
            relay.turn_on.assert_awaited_once()
            relay.turn_off.assert_not_awaited()
        assert relay.is_device_active is not turn_on

    async def test_float_residual_cycle_executes(self, _mock_call_later, freezer):
        """The 90-minute, 69-percent request executes its rebuilt 3725-second ON phase."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relay = make_timed_relay(100000)
        thermostat = make_thermostat()
        scheduler = CycleScheduler(
            make_hass(), thermostat, [relay], 5400,
            min_activation_delay=3725, min_deactivation_delay=0,
        )
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.69, force=True)
        assert thermostat._on_time_sec == 3725
        assert scheduler._states[0].on_time < 3725
        relay.turn_on.assert_awaited_once()

        freezer.tick(3725)
        await scheduler._tick()
        relay.turn_off.assert_awaited_once()

    async def test_zero_minima_execute_on_and_off(self, _mock_call_later, freezer):
        """Zero minima preserve both phases of an intermediate request."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relay = make_timed_relay(0)
        thermostat = make_thermostat()
        scheduler = CycleScheduler(make_hass(), thermostat, [relay], 300)
        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True)
        assert (thermostat._on_time_sec, thermostat._off_time_sec) == (150, 150)
        relay.turn_on.assert_awaited_once()
        freezer.tick(150)
        await scheduler._tick()
        relay.turn_off.assert_awaited_once()

    async def test_switch_off_every_cycle_at_equality(self, _mock_call_later, freezer):
        """Twelve consecutive 75 % cycles each turn the relay off (no continuous ON)."""
        freezer.move_to("2024-01-01T00:00:00Z")
        relay = make_timed_relay(100000)
        scheduler = CycleScheduler(
            make_hass(), make_thermostat(), [relay], 7200,
            min_activation_delay=1800, min_deactivation_delay=1800,
        )

        await scheduler.start_cycle(VThermHvacMode_HEAT, 0.75, force=True)
        for cycle in range(12):
            freezer.tick(5400)
            await scheduler._tick()
            assert relay.turn_off.await_count == 1, f"cycle {cycle} did not switch off"
            assert relay.is_device_active is False

            relay.turn_off.reset_mock()
            relay.turn_on.reset_mock()
            freezer.tick(1800)
            await scheduler._on_master_cycle_end(None)
            assert relay.turn_on.await_count == 1, f"cycle {cycle} did not restart ON"

    async def test_default_minima_cycle_behaviour(self, _mock_call_later, freezer):
        """Default minima (10 s / 0 s) keep the requested proportion without extra restriction."""
        freezer.move_to("2024-01-01T00:00:00Z")

        # 0 %: the relay is not turned on.
        idle_relay = make_timed_relay(100000)
        idle_scheduler = CycleScheduler(
            make_hass(), make_thermostat(), [idle_relay], 300,
            min_activation_delay=10, min_deactivation_delay=0,
        )
        await idle_scheduler.start_cycle(VThermHvacMode_HEAT, 0.0, force=True)
        idle_relay.turn_on.assert_not_awaited()

        # 50 %: ON for 150 s, then OFF for 150 s, as requested.
        mid_relay = make_timed_relay(100000)
        mid_scheduler = CycleScheduler(
            make_hass(), make_thermostat(), [mid_relay], 300,
            min_activation_delay=10, min_deactivation_delay=0,
        )
        await mid_scheduler.start_cycle(VThermHvacMode_HEAT, 0.5, force=True)
        mid_relay.turn_on.assert_awaited_once()
        freezer.tick(150)
        await mid_scheduler._tick()
        mid_relay.turn_off.assert_awaited_once()

        # 100 %: turned on immediately, never ticked off.
        full_relay = make_timed_relay(100000)
        full_scheduler = CycleScheduler(
            make_hass(), make_thermostat(), [full_relay], 300,
            min_activation_delay=10, min_deactivation_delay=0,
        )
        await full_scheduler.start_cycle(VThermHvacMode_HEAT, 1.0, force=True)
        full_relay.turn_on.assert_awaited_once()
        full_relay.turn_off.assert_not_awaited()
