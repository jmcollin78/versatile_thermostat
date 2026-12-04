# pylint: disable=unused-argument, line-too-long, protected-access, redefined-outer-name, wildcard-import, unused-wildcard-import, invalid-name
"""Bug condition exploration: restart of an over_climate VTherm in heat or cool.

Property 1 (bug condition): a restart delivers the mode and the setpoint without
concurrent `set_hvac_mode` / `set_temperature` calls, and a device left `off` is repaired.

`ServiceRegistry.async_call` is replaced by a recorder, so the mocked device keeps the state
it has (it never reacts to the commands): this is the "device left off" situation.
These tests encode the expected behavior: they fail as long as the bug exists.
"""
import logging
import random
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, PropertyMock, patch

import pytest
from homeassistant.components.climate import ATTR_HVAC_ACTION, ClimateEntity, ClimateEntityFeature, HVACAction
from homeassistant.core import HomeAssistant, ServiceRegistry, State
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from .commons import *
from .const import *
from custom_components.versatile_thermostat.underlyings import MAX_MODE_REPAIR_ATTEMPTS, UnderlyingClimate
from custom_components.versatile_thermostat.vtherm_hvac_mode import to_legacy_ha_hvac_mode
from .test_inhibition import CLIMATE, PRESETS, advance, climate_entry, climate_valve_entry

MODES = [VThermHvacMode_HEAT, VThermHvacMode_COOL]


class ClimateCalls:
    """Records the climate.* service calls in their order, with the blocking flag"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict, bool]] = []

    def clear(self) -> None:
        """Forget the recorded calls"""
        self.calls.clear()

    @property
    def summary(self) -> list[tuple[str, dict, bool]]:
        """(service, data, blocking) of the recorded calls"""
        return list(self.calls)


@pytest.fixture
def climate_calls():
    """Replace hass.services.async_call: the device never reacts"""
    recorder = ClimateCalls()

    async def fake_async_call(registry, domain, service, service_data=None, blocking=False, context=None, target=None, return_response=False):
        if domain == "climate" and (service_data or {}).get("entity_id") == CLIMATE:
            recorder.calls.append((service, dict(service_data), blocking))

    with patch.object(ServiceRegistry, "async_call", fake_async_call):
        yield recorder


async def fire_delay(hass: HomeAssistant, vtherm, seconds: float) -> None:
    """Move the fake time forward and fire the HA timers (delayed commands)"""
    vtherm._set_now(vtherm.now + timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


async def started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, entry_factory=climate_entry, **extra):
    """An over_climate VTherm in `mode` on a mocked device that is off"""
    fake_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, hvac_mode=VThermHvacMode_OFF)
    vtherm = await create_thermostat(hass, entry_factory(**{CONF_AC_MODE: mode == VThermHvacMode_COOL}, **extra), "climate.theoverclimatemockname", temps=PRESETS)
    vtherm._set_now(datetime.now(tz=get_tz(hass)))
    fake_temp_sensor.set_native_value(25 if mode == VThermHvacMode_COOL else 15)
    await hass.async_block_till_done()
    return vtherm, fake_climate


async def auto_stop_then_auto_start(hass, vtherm, mode, calls: ClimateCalls) -> None:
    """Put the VTherm in `mode`, auto-stop it, then auto-start it. Only the restart is left in `calls`"""
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    manager = vtherm.auto_start_stop_manager

    async def keep_detection() -> bool:
        # the feature is not configured: the detection is driven by the test, not by the algorithm
        return manager._is_auto_stop_detected

    with patch.object(manager, "refresh_state", side_effect=keep_detection):
        manager._is_auto_stop_detected = True
        vtherm.requested_state.force_changed()
        await vtherm.update_states(force=True)
        await hass.async_block_till_done()
        assert vtherm.vtherm_hvac_mode == VThermHvacMode_OFF
        await fire_delay(hass, vtherm, 10)
        calls.clear()
        manager._is_auto_stop_detected = False
        vtherm.requested_state.force_changed()
        await vtherm.update_states(force=True)
        await hass.async_block_till_done()
        assert vtherm.vtherm_hvac_mode == mode


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_auto_start_sends_a_single_combined_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """Auto-start: exactly one climate call for the cycle, set_temperature carrying hvac_mode"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await auto_stop_then_auto_start(hass, vtherm, mode, climate_calls)

    calls = climate_calls.summary
    assert len(calls) == 1, f"concurrent commands: {[(service, data) for service, data, _ in calls]}"
    service, data, _ = calls[0]
    assert service == "set_temperature"
    assert data["hvac_mode"] == str(mode)
    assert "temperature" in data
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_device_left_off_after_restart_is_repaired(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The device stays off after the restart: 2 s later set_hvac_mode is sent, then set_temperature, both blocking"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await auto_stop_then_auto_start(hass, vtherm, mode, climate_calls)
    assert hass.states.get(CLIMATE).state == str(VThermHvacMode_OFF)
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)

    calls = climate_calls.summary
    assert [service for service, _, _ in calls] == ["set_hvac_mode", "set_temperature"], f"repair calls: {[(service, data, blocking) for service, data, blocking in calls]}"
    assert calls[0][1]["hvac_mode"] == str(mode)
    assert all(blocking for _, _, blocking in calls)
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_reported_off_schedules_a_repair(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The device reports off while the VTherm expects heat or cool: a repair is sent with the mode first"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    # the device follows the VTherm, then switches itself off
    await fake_climate.async_set_hvac_mode(to_legacy_ha_hvac_mode(mode))
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 10)
    climate_calls.clear()
    await fake_climate.async_set_hvac_mode(HVACMode.OFF)
    await hass.async_block_till_done()
    assert hass.states.get(CLIMATE).state == str(VThermHvacMode_OFF)
    assert vtherm.vtherm_hvac_mode == mode

    await fire_delay(hass, vtherm, 2.5)

    calls = climate_calls.summary
    assert "set_hvac_mode" in [service for service, _, _ in calls], f"no repair, calls: {[(service, data) for service, data, _ in calls]}"
    assert calls[0][0] == "set_hvac_mode"
    assert calls[0][1]["hvac_mode"] == str(mode)
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_reported_off_is_not_repaired_when_the_repair_option_is_disabled(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """repair_incorrect_state disabled: the check that follows a VTherm restart still runs, but an off chosen later by the device is left alone"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, **{CONF_REPAIR_INCORRECT_STATE: False})
    assert not vtherm.repair_incorrect_state_manager.is_configured
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    # the restart check runs whatever the option: the device still off receives the mode
    await fire_delay(hass, vtherm, 2.5)
    assert [service for service, _, _ in climate_calls.summary][:2] == ["set_hvac_mode", "set_temperature"]
    # the recorded calls do not reach the mock: the device follows the VTherm, then switches itself off
    await fake_climate.async_set_hvac_mode(to_legacy_ha_hvac_mode(mode))
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 10)
    climate_calls.clear()

    await fake_climate.async_set_hvac_mode(HVACMode.OFF)
    await hass.async_block_till_done()
    assert hass.states.get(CLIMATE).state == str(VThermHvacMode_OFF)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 2.5)

    assert all(service != "set_hvac_mode" for service, _, _ in climate_calls.summary), climate_calls.summary
    assert vtherm.underlying_entity(0)._cancel_set_temperature_later is None
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_valve_regulation_transition_sends_a_single_combined_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """Valve regulation: the forced transition regulation does not send a second command"""
    await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=0, min=0, max=100)
    await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=100, min=0, max=100)
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, entry_factory=climate_valve_entry)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    climate_calls.clear()

    await vtherm.async_set_hvac_mode(mode)
    await hass.async_block_till_done()

    calls = climate_calls.summary
    assert vtherm.have_valve_regulation
    assert len(calls) == 1, f"concurrent commands: {[(service, data) for service, data, _ in calls]}"
    service, data, _ = calls[0]
    assert service == "set_temperature"
    assert data["hvac_mode"] == str(mode)
    vtherm.remove_thermostat()


##
## Unit and integration tests of the fix
##
LINGERING = [pytest.mark.parametrize("expected_lingering_tasks", [True]), pytest.mark.parametrize("expected_lingering_timers", [True])]
MODE_FEATURE_LOGGER = "custom_components.versatile_thermostat.underlyings"


def lingering(func):
    """Allow the pending HA timers and tasks of a VTherm test"""
    for mark in LINGERING:
        func = mark(func)
    return func


def blocking_flags(calls: ClimateCalls) -> list[tuple[str, bool]]:
    """(service, blocking) of the recorded calls, in order"""
    return [(service, blocking) for service, _, blocking in calls.summary]


async def restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, **extra):
    """An over_climate VTherm just started in `mode` on a device that is still off: the repair is scheduled"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, **extra)
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    return vtherm, vtherm.underlying_entity(0), fake_climate


async def report_off(under, mode) -> None:
    """The device reports off while the VTherm expects `mode`"""
    await under._underlying_changed(CLIMATE, State(CLIMATE, "off"), State(CLIMATE, str(mode)))


def giving_up_warnings(caplog) -> int:
    """Number of times the repair gave up"""
    return sum("keeps reporting off" in record.getMessage() for record in caplog.records)


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_set_hvac_mode_heat_cool_sets_the_pending_mode_and_sends_nothing(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """set_hvac_mode(heat/cool) returns True, sends no service call and keeps the mode pending"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    assert await under.set_hvac_mode(mode) is True

    assert climate_calls.summary == []
    assert under._mode_not_sent
    assert under._hvac_mode == mode
    assert under._cancel_set_temperature_later is not None
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_set_temperature_carries_the_pending_mode_once(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The first set_temperature adds hvac_mode and clears the pending mode, the next one is plain"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    await under.set_hvac_mode(mode)
    climate_calls.clear()

    assert await under.set_temperature(20, None, None) is True
    assert await under.set_temperature(21, None, None) is True

    (first, second) = climate_calls.summary
    assert first[0] == second[0] == "set_temperature"
    assert first[1]["hvac_mode"] == str(mode)
    assert first[1]["temperature"] == 20
    assert "hvac_mode" not in second[1]
    assert not under._mode_not_sent
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_pending_mode_is_kept_when_the_call_has_no_temperature(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """Without the TARGET_TEMPERATURE feature the call cannot carry the mode: it stays pending for the repair"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    await under.set_hvac_mode(mode)
    climate_calls.clear()

    with patch.object(UnderlyingClimate, "supported_features", new_callable=PropertyMock, return_value=ClimateEntityFeature(0)):
        await under.set_temperature(20, None, None)

    assert [(service, "hvac_mode" in data) for service, data, _ in climate_calls.summary] == [("set_temperature", False)]
    assert under._mode_not_sent
    assert under._hvac_mode == mode
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_repair_with_the_expected_mode_only_resends_the_temperature(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The device reached the expected mode within the delay: a plain, non blocking set_temperature and no mode command"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await fake_climate.async_set_hvac_mode(to_legacy_ha_hvac_mode(mode))
    await hass.async_block_till_done()
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)

    assert [(service, "hvac_mode" in data, blocking) for service, data, blocking in climate_calls.summary] == [("set_temperature", False, False)]
    assert under._mode_repair_attempts == 0
    assert not under._mode_not_sent
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_blocked_mode_command_records_no_pending_mode(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """A blocked set_hvac_mode sends nothing and does not leave a pending mode behind"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    with patch.object(under, "is_command_blocked", return_value=True):
        await under.set_hvac_mode(mode)
        await under.set_temperature(20, None, None)

    assert not under._mode_not_sent
    assert all("hvac_mode" not in data for _, data, _ in climate_calls.summary)
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_off_clears_the_pending_mode_and_cancels_the_repair(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """HEAT/COOL then OFF before any set_temperature: only the off command is sent, no pending mode, no repair.
    The same HEAT to OFF sequence through the thermostat is covered by test_turn_off_sends_only_off_and_cancels_the_repair"""
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await under.set_hvac_mode(mode)
    assert under._mode_not_sent
    assert under._hvac_mode == mode
    climate_calls.clear()

    assert await under.set_hvac_mode(VThermHvacMode_OFF) is True
    assert not under._mode_not_sent
    assert under._cancel_set_temperature_later is None
    assert [(service, data["hvac_mode"]) for service, data, _ in climate_calls.summary] == [("set_hvac_mode", "off")]

    climate_calls.clear()
    await fire_delay(hass, vtherm, 10)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_cancel_delayed_commands_clears_the_pending_mode_and_the_repair(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The cancel path used by the inhibition drops the pending mode and the scheduled repair"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    await under.set_hvac_mode(mode)
    assert under._mode_not_sent
    assert under._hvac_mode == mode
    climate_calls.clear()

    under._cancel_delayed_commands()

    assert not under._mode_not_sent
    assert under._cancel_set_temperature_later is None
    await fire_delay(hass, vtherm, 10)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_reported_off_within_the_restart_window_is_not_adopted_and_is_repaired(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """follow_underlying_temp_change: an off reported while the restart is pending is not adopted, the repair restores the mode.
    An off reported outside the window is adopted: see test_follow_underlying_adopts_the_reported_mode"""
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    vtherm.set_follow_underlying_temp_change(True)
    vtherm._on_external_command_received()
    assert under._mode_not_sent or under._cancel_set_temperature_later is not None
    climate_calls.clear()

    with patch.object(vtherm, "update_states", new=AsyncMock()) as update:
        await report_off(under, mode)
    update.assert_not_awaited()
    assert vtherm.requested_state.hvac_mode == mode
    assert vtherm.vtherm_hvac_mode == mode

    await fire_delay(hass, vtherm, 2.5)

    assert blocking_flags(climate_calls) == [("set_hvac_mode", True), ("set_temperature", True)]
    assert climate_calls.summary[0][1]["hvac_mode"] == str(mode)
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_reported_off_after_the_restart_window_is_adopted(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """follow_underlying_temp_change: once the repair has run the window is closed, a reported off is adopted and no repair follows"""
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await fire_delay(hass, vtherm, 2.5)
    assert not under._mode_not_sent and under._cancel_set_temperature_later is None
    vtherm.set_follow_underlying_temp_change(True)
    vtherm._on_external_command_received()
    under._last_off_sent_datetime = None
    climate_calls.clear()

    with patch.object(vtherm, "update_states", new=AsyncMock()) as update:
        await report_off(under, mode)
    update.assert_awaited_once_with(_command_cause="underlying_tracking")
    assert vtherm.requested_state.hvac_mode == VThermHvacMode_OFF

    await fire_delay(hass, vtherm, 5)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_a_reported_off_schedules_the_repair_only_once(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """Two reports of off before the repair fires lead to a single repair"""
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await fire_delay(hass, vtherm, 2.5)
    climate_calls.clear()

    await report_off(under, mode)
    await report_off(under, mode)
    await fire_delay(hass, vtherm, 2.5)

    assert [service for service, _, _ in climate_calls.summary] == ["set_hvac_mode", "set_temperature"]
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_repair_is_capped_with_a_single_warning_and_the_counter_resets(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, caplog, mode):
    """A device that keeps refusing: three repairs, one warning, nothing more. A device seen in the expected mode or a new VTherm mode command rearms the counter"""
    caplog.set_level(logging.WARNING, logger=MODE_FEATURE_LOGGER)
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    climate_calls.clear()

    # the restart repair is the first attempt, then each reported off schedules one more
    await fire_delay(hass, vtherm, 2.5)
    for _ in range(MAX_MODE_REPAIR_ATTEMPTS - 1):
        await report_off(under, mode)
        await fire_delay(hass, vtherm, 2.5)
    assert under._mode_repair_attempts == MAX_MODE_REPAIR_ATTEMPTS
    assert [service for service, _, _ in climate_calls.summary].count("set_hvac_mode") == MAX_MODE_REPAIR_ATTEMPTS
    assert giving_up_warnings(caplog) == 0

    climate_calls.clear()
    for _ in range(3):
        await report_off(under, mode)
        await fire_delay(hass, vtherm, 2.5)
    assert climate_calls.summary == []
    assert under._cancel_set_temperature_later is None
    assert giving_up_warnings(caplog) == 1

    # the device is seen in the expected mode: the counter and the warning are rearmed
    await under._underlying_changed(CLIMATE, State(CLIMATE, str(mode), {ATTR_HVAC_ACTION: HVACAction.HEATING}), State(CLIMATE, "off"))
    assert under._mode_repair_attempts == 0
    await report_off(under, mode)
    await fire_delay(hass, vtherm, 2.5)
    assert [service for service, _, _ in climate_calls.summary] == ["set_hvac_mode", "set_temperature"]

    # a new VTherm mode command rearms the counter too
    under._mode_repair_attempts = MAX_MODE_REPAIR_ATTEMPTS
    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    await vtherm.async_set_hvac_mode(mode)
    await hass.async_block_till_done()
    assert under._mode_repair_attempts == 0
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("reports", [4, 6])
@pytest.mark.parametrize("mode", MODES)
async def test_repair_mode_commands_never_exceed_the_cap_between_two_mode_changes(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, reports):
    """Property: for any number of reported off, at most MAX_MODE_REPAIR_ATTEMPTS repair mode commands are sent"""
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)
    for _ in range(reports):
        await report_off(under, mode)
        await fire_delay(hass, vtherm, 2.5)

    mode_commands = [call for call in climate_calls.summary if call[0] == "set_hvac_mode"]
    assert len(mode_commands) == MAX_MODE_REPAIR_ATTEMPTS
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_device_ignoring_the_mode_of_set_temperature_ends_in_the_mode(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, mode):
    """The entity ignores the hvac_mode of set_temperature: no error, the device stays off, the repair then sets the mode"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    received: list[dict] = []

    async def ignore_hvac_mode(**kwargs):
        received.append(dict(kwargs))
        kwargs.pop("hvac_mode", None)
        await ClimateEntity.async_set_temperature(fake_climate, **kwargs)

    with patch.object(fake_climate, "async_set_temperature", ignore_hvac_mode):
        await vtherm.async_set_hvac_mode(mode)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()
        assert received and received[0]["hvac_mode"] == to_legacy_ha_hvac_mode(mode)
        assert fake_climate.hvac_mode == HVACMode.OFF

        await fire_delay(hass, vtherm, 2.5)
        await hass.async_block_till_done()

    assert fake_climate.hvac_mode == to_legacy_ha_hvac_mode(mode)
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_auto_start_with_a_device_turning_off_on_a_stale_set_temperature_ends_in_the_mode(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, mode):
    """Integration: the device turns itself off on the first set_temperature after the restart. The repair brings it back to the mode"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    stale = {"pending": False}

    async def turn_off_once(**kwargs):
        if stale["pending"]:
            stale["pending"] = False
            await fake_climate.async_set_hvac_mode(HVACMode.OFF)
            return
        await ClimateEntity.async_set_temperature(fake_climate, **kwargs)

    with patch.object(fake_climate, "async_set_temperature", turn_off_once):
        await vtherm.async_set_hvac_mode(mode)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()
        await fake_climate.async_set_hvac_mode(to_legacy_ha_hvac_mode(mode))
        await hass.async_block_till_done()
        await fire_delay(hass, vtherm, 10)
        await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
        await hass.async_block_till_done()
        assert fake_climate.hvac_mode == HVACMode.OFF
        await fire_delay(hass, vtherm, 10)

        stale["pending"] = True
        await vtherm.async_set_hvac_mode(mode)
        await hass.async_block_till_done()
        assert fake_climate.hvac_mode == HVACMode.OFF
        await fire_delay(hass, vtherm, 2.5)
        await hass.async_block_till_done()

    assert fake_climate.hvac_mode == to_legacy_ha_hvac_mode(mode)
    assert vtherm.vtherm_hvac_mode == mode
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_setpoint_modifier_with_the_restart_sends_the_adjusted_temperature_with_the_mode(hass: HomeAssistant, skip_send_event, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_climate):
    """The adjusted temperature is sent first as a plain call, then the mode is delivered with the adjusted temperature, never alone"""
    from .test_setpoint_modifier import create_modified_thermostat

    entity, _, _ = await create_modified_thermostat(hass)
    commands: list[tuple[str, dict]] = []

    async def fake_async_call(registry, domain, service, service_data=None, blocking=False, context=None, target=None, return_response=False):
        if domain == "climate" and (service_data or {}).get("entity_id") == "climate.mock_climate":
            commands.append((service, dict(service_data)))

    with patch.object(ServiceRegistry, "async_call", fake_async_call):
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()

    assert commands[0] == ("set_temperature", {"entity_id": "climate.mock_climate", "temperature": 20})
    assert "set_hvac_mode" not in [service for service, _ in commands]
    carrying = [data for _, data in commands if "hvac_mode" in data]
    assert len(carrying) == 1
    assert carrying[0]["hvac_mode"] == HVACMode.HEAT
    assert carrying[0]["temperature"] == 20
    entity.remove_thermostat()


@lingering
@pytest.mark.parametrize("seed", [2310, 7, 42])
async def test_mode_commands_never_overlap_temperature_commands(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, seed):
    """Property: over random sequences of mode, setpoint, reported off and delay events, a heat/cool mode command is only
    sent by the repair, blocking and directly followed by a blocking set_temperature, and a set_temperature carrying
    the mode never directly follows a heat/cool mode command"""
    rnd = random.Random(seed)
    mode = rnd.choice(MODES)
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)

    for _ in range(10):
        event = rnd.choice(["mode_on", "mode_off", "temperature", "reported_off", "delay"])
        if event == "mode_on":
            await vtherm.async_set_hvac_mode(mode)
        elif event == "mode_off":
            await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
        elif event == "temperature":
            await vtherm.async_set_temperature(temperature=round(rnd.uniform(16, 28), 1))
        elif event == "reported_off":
            await report_off(under, mode)
        else:
            await fire_delay(hass, vtherm, rnd.choice([0.5, 2.5]))
        await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 2.5)

    calls = climate_calls.summary
    heat_cool = {str(VThermHvacMode_HEAT), str(VThermHvacMode_COOL)}
    for index, (service, data, blocking) in enumerate(calls):
        following = calls[index + 1] if index + 1 < len(calls) else None
        if service == "set_hvac_mode" and data["hvac_mode"] in heat_cool:
            assert blocking, f"non blocking mode command in {calls}"
            assert following is not None and following[0] == "set_temperature" and following[2], f"mode not followed by a blocking temperature in {calls}"
        if service == "set_temperature" and "hvac_mode" in data:
            assert not blocking
            previous = calls[index - 1] if index else None
            assert previous is None or not (previous[0] == "set_hvac_mode" and previous[1]["hvac_mode"] in heat_cool), f"concurrent commands in {calls}"
    vtherm.remove_thermostat()
