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
from custom_components.versatile_thermostat.base_manager import BaseFeatureManager
from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI
from custom_components.versatile_thermostat.underlyings import MAX_MODE_REPAIR_ATTEMPTS, MODE_REPAIR_STABLE_SEC, UnderlyingClimate, resend_delay_sec
from custom_components.versatile_thermostat.operation_context import OperationContext, operation_scope, restore_operation_context
from custom_components.versatile_thermostat.vtherm_hvac_mode import to_legacy_ha_hvac_mode
from vtherm_api import UnderlyingCommandKind, UnderlyingCommandOutcome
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


class FakeAutoStartStopManager(BaseFeatureManager):
    """Minimal plugin manager owning the auto_start_stop slot: the test sets `want_stop`,
    the next refresh_state applies it, as a plugin deciding on its own would"""

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat, thermostat.hass, "fake_auto_start_stop")
        self.want_stop = False
        self._stopped = False

    def post_init(self, entry_infos) -> None:
        """Nothing to initialize"""

    async def start_listening(self, force: bool = False) -> None:
        """Nothing to listen"""

    async def refresh_state(self) -> bool:
        self._stopped = self.want_stop
        return self._stopped

    async def refresh_and_update_if_changed(self) -> bool:
        return False

    def reset_switch_delay(self) -> None:
        """Nothing to reset"""

    @property
    def is_auto_stop_detected(self) -> bool:
        return self._stopped

    @property
    def stop_mode(self) -> VThermHvacMode:
        return VThermHvacMode_OFF

    @property
    def keep_regulating_when_stopped(self) -> bool:
        return False

    @property
    def is_configured(self) -> bool:
        return True

    @property
    def is_detected(self) -> bool:
        return self._stopped


class FakeAutoStartStopFactory:
    """Registers the fake manager under the stable name of the auto-start/stop slot"""

    name = CONF_AUTO_START_STOP_STABLE_NAME

    def supports(self, thermostat) -> bool:
        return getattr(thermostat, "is_over_climate", False)

    def create(self, thermostat) -> FakeAutoStartStopManager:
        return FakeAutoStartStopManager(thermostat)


async def started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, entry_factory=climate_entry, auto_start_stop=False, **extra):
    """An over_climate VTherm in `mode` on a mocked device that is off. `auto_start_stop` registers the fake plugin before the creation"""
    if auto_start_stop:
        VersatileThermostatAPI.get_vtherm_api(hass).register_feature_manager(FakeAutoStartStopFactory())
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
    assert isinstance(manager, FakeAutoStartStopManager)

    manager.want_stop = True
    await vtherm.async_control_heating(force=True)
    await hass.async_block_till_done()
    assert vtherm.vtherm_hvac_mode == VThermHvacMode_OFF
    await fire_delay(hass, vtherm, 10)
    calls.clear()
    manager.want_stop = False
    await vtherm.async_control_heating(force=True)
    await hass.async_block_till_done()
    assert vtherm.vtherm_hvac_mode == mode


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_auto_start_sends_a_single_combined_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """Auto-start: exactly one climate call for the cycle, set_temperature carrying hvac_mode"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, auto_start_stop=True)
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
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, auto_start_stop=True)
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


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_valve_regulation_restart_with_unchanged_target_sends_the_mode_with_the_setpoint(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """Valve regulation: back to heat/cool with the setpoint already sent, the pending mode still leaves at once with that setpoint,
    because the device may have lost its setpoint while it was off"""
    await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=0, min=0, max=100)
    await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=100, min=0, max=100)
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, entry_factory=climate_valve_entry)
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, resend_delay_sec + 1)

    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    await hass.async_block_till_done()
    climate_calls.clear()

    await vtherm.async_set_hvac_mode(mode)
    await hass.async_block_till_done()

    calls = climate_calls.summary
    assert len(calls) == 1, f"commands at the restart: {[(service, data) for service, data, _ in calls]}"
    service, data, _ = calls[0]
    assert service == "set_temperature"
    assert data["hvac_mode"] == str(mode)
    assert data["temperature"] == vtherm.target_temperature
    assert vtherm.underlying_entity(0).is_mode_pending is False

    # the device applies the command: neither a forced cycle nor the 2 s check sends the same setpoint again
    fake_climate.set_temperature(hvac_mode=to_legacy_ha_hvac_mode(mode), temperature=data["temperature"])
    await hass.async_block_till_done()
    climate_calls.clear()
    await vtherm._send_regulated_temperature(force=True)
    await fire_delay(hass, vtherm, resend_delay_sec + 1)
    assert climate_calls.summary == []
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


async def report_mode(under, mode) -> None:
    """The device reports the expected `mode` after having been off"""
    await under._underlying_changed(CLIMATE, State(CLIMATE, str(mode), {ATTR_HVAC_ACTION: HVACAction.HEATING}), State(CLIMATE, "off"))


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
    """A device that keeps refusing: three repairs, one warning, nothing more. Seeing the device in the expected mode does not rearm the counter, a stable period does"""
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

    # the device is seen in the expected mode: the counter and the warning are kept
    await report_mode(under, mode)
    assert under._mode_repair_attempts == MAX_MODE_REPAIR_ATTEMPTS
    assert under._mode_repair_warned
    await report_off(under, mode)
    await fire_delay(hass, vtherm, 2.5)
    assert climate_calls.summary == []

    # more than the stability window after the last repair, the counter and the warning are rearmed
    await fire_delay(hass, vtherm, MODE_REPAIR_STABLE_SEC + 1)
    climate_calls.clear()
    await report_off(under, mode)
    await fire_delay(hass, vtherm, 2.5)
    assert [service for service, _, _ in climate_calls.summary] == ["set_hvac_mode", "set_temperature"]
    assert under._mode_repair_attempts == 1
    assert not under._mode_repair_warned
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_a_device_falling_back_to_off_after_each_repair_is_repaired_at_most_the_cap(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, caplog, mode):
    """The device accepts the mode then reports off one second later, again and again: seeing it in the expected mode
    between two repairs must not rearm the counter. Three repairs, one warning, no more command"""
    caplog.set_level(logging.WARNING, logger=MODE_FEATURE_LOGGER)
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)
    for _ in range(MAX_MODE_REPAIR_ATTEMPTS + 3):
        await report_mode(under, mode)
        await fire_delay(hass, vtherm, 1)
        await report_off(under, mode)
        await fire_delay(hass, vtherm, 2.5)

    assert [service for service, _, _ in climate_calls.summary].count("set_hvac_mode") == MAX_MODE_REPAIR_ATTEMPTS
    assert giving_up_warnings(caplog) == 1
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_an_isolated_off_long_after_the_last_repair_is_repaired(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The counter is rearmed by time: an off reported more than the stability window after a repair is repaired,
    and it counts as the first repair of a new series"""
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await fire_delay(hass, vtherm, 2.5)
    assert under._mode_repair_attempts == 1
    await report_mode(under, mode)
    climate_calls.clear()

    await fire_delay(hass, vtherm, MODE_REPAIR_STABLE_SEC + 1)
    climate_calls.clear()
    await report_off(under, mode)
    await fire_delay(hass, vtherm, 2.5)

    assert [service for service, _, _ in climate_calls.summary] == ["set_hvac_mode", "set_temperature"]
    assert under._mode_repair_attempts == 1
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_a_new_mode_command_of_the_vtherm_rearms_the_repair(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, caplog, mode):
    """Once the cap is reached, a new heat or cool command of the VTherm resets the counter and the warning"""
    caplog.set_level(logging.WARNING, logger=MODE_FEATURE_LOGGER)
    vtherm, under, _ = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await fire_delay(hass, vtherm, 2.5)
    for _ in range(MAX_MODE_REPAIR_ATTEMPTS + 1):
        await report_off(under, mode)
        await fire_delay(hass, vtherm, 2.5)
    assert under._mode_repair_attempts == MAX_MODE_REPAIR_ATTEMPTS
    assert giving_up_warnings(caplog) == 1

    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    await vtherm.async_set_hvac_mode(mode)
    await hass.async_block_till_done()
    assert under._mode_repair_attempts == 0
    assert not under._mode_repair_warned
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


##
## The 2 s check sends only what the device is missing
##
def device_holds_setpoint(fake_climate, under, mode, temperature=None) -> float:
    """The device is in `mode` and reports the setpoint the check would send"""
    sent = under.clamp_sent_value(under.last_sent_temperature if temperature is None else temperature)
    fake_climate.set_temperature(hvac_mode=to_legacy_ha_hvac_mode(mode), temperature=sent)
    return sent


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_sends_nothing_when_the_device_holds_the_mode_and_the_setpoint(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The device is in the expected mode and reports the setpoint: the 2 s check sends no command"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    device_holds_setpoint(fake_climate, under, mode)
    await hass.async_block_till_done()
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)

    assert climate_calls.summary == []
    assert under._mode_repair_attempts == 0
    assert not under._mode_not_sent
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_reports_the_skipped_setpoint_as_already_in_place(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """The skipped send is reported to the plugins under the deferred operation, with no service call"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    sent = device_holds_setpoint(fake_climate, under, mode)
    await hass.async_block_till_done()
    climate_calls.clear()

    with patch.object(vtherm.external_manager, "async_on_underlying_command_sent", AsyncMock()) as hook, restore_operation_context(vtherm, OperationContext("test", None)):
        await under._repair("test")

    assert climate_calls.summary == []
    (report,) = [call.args[0] for call in hook.await_args_list]
    assert (report.kind, report.outcome, report.target_temperature, report.is_deferred) == (UnderlyingCommandKind.TARGET_TEMPERATURE, UnderlyingCommandOutcome.ALREADY_IN_PLACE, sent, True)
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_sends_the_setpoint_when_the_device_reports_another_one(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """A lazy device that kept its previous setpoint receives a plain set_temperature"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    sent = under.last_sent_temperature
    device_holds_setpoint(fake_climate, under, mode, temperature=sent + 3)
    await hass.async_block_till_done()
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)

    assert [(service, data.get("temperature"), blocking) for service, data, blocking in climate_calls.summary] == [("set_temperature", sent, False)]
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_sends_the_setpoint_when_the_device_reports_none(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """A missing reported setpoint counts as different"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    device_holds_setpoint(fake_climate, under, mode)
    await hass.async_block_till_done()
    climate_calls.clear()

    with patch.object(UnderlyingClimate, "underlying_target_temperature", new_callable=PropertyMock, return_value=None):
        await fire_delay(hass, vtherm, 2.5)

    assert [service for service, _, _ in climate_calls.summary] == ["set_temperature"]
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_sends_the_mode_then_the_setpoint_even_when_the_setpoint_is_reported(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """A device in the wrong mode keeps the sequence mode then setpoint, both awaited, whatever it reports"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    sent = under.clamp_sent_value(under.last_sent_temperature)
    fake_climate.set_temperature(hvac_mode="off", temperature=sent)
    await hass.async_block_till_done()
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)

    assert blocking_flags(climate_calls) == [("set_hvac_mode", True), ("set_temperature", True)]
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_sends_the_setpoint_with_a_mode_still_pending(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """A mode still pending when the check runs leaves with the setpoint, even if the device reports that setpoint"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    device_holds_setpoint(fake_climate, under, mode)
    await hass.async_block_till_done()
    under._mode_not_sent = True
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)

    assert [service for service, _, _ in climate_calls.summary] == ["set_temperature"]
    assert not under._mode_not_sent
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_compares_the_setpoint_after_the_device_step(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """A device with a 0.5 step that reports the rounded setpoint is not commanded again"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    fake_climate._attr_target_temperature_step = 0.5
    fake_climate.set_temperature(hvac_mode=to_legacy_ha_hvac_mode(mode), temperature=23.5)
    await hass.async_block_till_done()
    device_holds_setpoint(fake_climate, under, mode, temperature=23.3)
    under._last_sent_temperature = 23.3
    await hass.async_block_till_done()
    assert under.clamp_sent_value(23.3) == 23.5
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)

    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_check_resends_once_for_a_device_that_rounds_off_its_declared_step(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """A device that reports another value than the one adapted to its declared step gets one command, never a loop"""
    vtherm, under, fake_climate = await restarted_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    fake_climate._attr_target_temperature_step = 0.5
    fake_climate.set_temperature(hvac_mode=to_legacy_ha_hvac_mode(mode), temperature=23.0)
    await hass.async_block_till_done()
    under._last_sent_temperature = 23.3
    climate_calls.clear()

    await fire_delay(hass, vtherm, 2.5)
    await fire_delay(hass, vtherm, 10)

    assert [service for service, _, _ in climate_calls.summary] == ["set_temperature"]
    vtherm.remove_thermostat()


@pytest.mark.parametrize(
    "features, attributes, expected",
    [
        (ClimateEntityFeature.TARGET_TEMPERATURE, {"temperature": 21.0}, True),
        (ClimateEntityFeature.TARGET_TEMPERATURE, {"temperature": 21.0000001}, True),
        (ClimateEntityFeature.TARGET_TEMPERATURE, {"temperature": 21.5}, False),
        (ClimateEntityFeature.TARGET_TEMPERATURE, {}, False),
        (ClimateEntityFeature.TARGET_TEMPERATURE_RANGE, {"target_temp_low": 21.0, "target_temp_high": 21.0}, True),
        (ClimateEntityFeature.TARGET_TEMPERATURE_RANGE, {"target_temp_low": 21.0, "target_temp_high": 23.0}, False),
        (ClimateEntityFeature.TARGET_TEMPERATURE_RANGE, {"target_temp_low": 21.0}, False),
        (ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.TARGET_TEMPERATURE_RANGE, {"target_temp_low": 21.0, "target_temp_high": 21.0}, False),
        (ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.TARGET_TEMPERATURE_RANGE, {"target_temp_low": 21.0, "target_temp_high": 21.0, "temperature": 21.0}, True),
    ],
)
def test_is_setpoint_reported(features, attributes, expected):
    """Every value set_temperature sends must be reported: both bounds of a range device, the target for the others"""
    under = object.__new__(UnderlyingClimate)
    with patch.object(UnderlyingClimate, "supported_features", new_callable=PropertyMock, return_value=features), patch.object(
        UnderlyingClimate, "get_underlying_attribute", lambda _self, name: attributes.get(name)
    ):
        assert under.is_setpoint_reported(21.0) is expected


@lingering
@pytest.mark.parametrize("mode", MODES)
async def test_demand_setpoint_already_reported_still_delivers_the_pending_mode(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode):
    """An external demand that sets heat/cool and a setpoint the device already reports must not leave the mode pending"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    operation = OperationContext("external", "demand-1")
    with patch.object(UnderlyingClimate, "underlying_target_temperature", new_callable=PropertyMock, return_value=20):
        await under.set_hvac_mode(mode)
        climate_calls.clear()
        with operation_scope(vtherm, operation):
            await under.set_temperature(20, None, None)

    assert not under._mode_not_sent
    assert [(service, data.get("hvac_mode"), data.get("temperature")) for service, data, _ in climate_calls.summary] == [("set_temperature", str(mode), 20)]

    # nothing waits for the repair: it finds the mode delivered and sends nothing
    climate_calls.clear()
    await fire_delay(hass, vtherm, resend_delay_sec + 1)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@lingering
async def test_demand_setpoint_already_reported_without_pending_mode_sends_nothing(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls):
    """Without a pending mode, an external demand with a setpoint the device already reports sends no command"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, VThermHvacMode_HEAT)
    under = vtherm.underlying_entity(0)
    assert not under._mode_not_sent
    climate_calls.clear()
    with patch.object(UnderlyingClimate, "underlying_target_temperature", new_callable=PropertyMock, return_value=20):
        with operation_scope(vtherm, OperationContext("external", "demand-1")):
            assert await under.set_temperature(20, None, None) is False

    assert climate_calls.summary == []
    assert under.last_sent_temperature == 20
    vtherm.remove_thermostat()


RESET_SETPOINT = 17


@pytest.fixture
def resetting_device():
    """Apply the climate.* calls to the mocked device like Home Assistant does (hvac_mode first, then the temperature).
    The device sets its setpoint to RESET_SETPOINT each time it goes from off to heat/cool. Records the calls."""
    recorder = ClimateCalls()
    holder = {}

    async def fake_async_call(registry, domain, service, service_data=None, blocking=False, context=None, target=None, return_response=False):
        if domain != "climate" or (service_data or {}).get("entity_id") != CLIMATE:
            return
        device = holder.get("device")
        if device is None:
            return
        recorder.calls.append((service, dict(service_data), blocking))
        mode = service_data.get("hvac_mode")
        if mode is not None:
            if device._attr_hvac_mode == VThermHvacMode_OFF and mode != VThermHvacMode_OFF:
                device._attr_native_target_temperature = RESET_SETPOINT
            device._attr_hvac_mode = mode
        if service == "set_temperature" and service_data.get("temperature") is not None:
            device._attr_native_target_temperature = service_data["temperature"]
        device._calculate_hvac_action()
        device._write_ha_state()

    recorder.holder = holder
    with patch.object(ServiceRegistry, "async_call", fake_async_call):
        yield recorder


def sequence(recorder) -> list[tuple[str, str | None, float | None]]:
    """(service, hvac_mode, temperature) of the recorded calls"""
    return [(service, data.get("hvac_mode"), data.get("temperature")) for service, data, _ in recorder.calls]


@lingering
async def test_device_resetting_its_setpoint_ends_at_the_target_with_a_demand(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, resetting_device):
    """Path (a): external demand, the device reports the cached setpoint while off, then turns on and resets to 17"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, VThermHvacMode_HEAT)
    resetting_device.holder["device"] = fake_climate
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, resend_delay_sec + 1)
    target = vtherm.target_temperature
    under = vtherm.underlying_entity(0)
    # the device went off by itself and still reports the setpoint it had
    fake_climate._attr_hvac_mode = VThermHvacMode_OFF
    fake_climate._attr_native_target_temperature = target
    fake_climate._write_ha_state()
    await hass.async_block_till_done()
    resetting_device.clear()

    await under.set_hvac_mode(VThermHvacMode_HEAT)
    with operation_scope(vtherm, OperationContext("external", "demand-1")):
        await under.set_temperature(target, None, None)
    await fire_delay(hass, vtherm, resend_delay_sec + 1)

    print("COMMANDS (a):", sequence(resetting_device))
    assert fake_climate._attr_hvac_mode == VThermHvacMode_HEAT
    assert fake_climate._attr_native_target_temperature == target
    vtherm.remove_thermostat()


@lingering
async def test_device_resetting_its_setpoint_ends_at_the_target_with_regulation(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, resetting_device):
    """Path (b): regulation and the 2 s repair, the device reports the cached setpoint while off, then turns on and resets to 17"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, VThermHvacMode_HEAT)
    resetting_device.holder["device"] = fake_climate
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    target = vtherm.target_temperature
    fake_climate._attr_native_target_temperature = target
    fake_climate._write_ha_state()
    await hass.async_block_till_done()
    resetting_device.clear()

    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, resend_delay_sec + 1)

    print("COMMANDS (b):", sequence(resetting_device))
    assert fake_climate._attr_hvac_mode == VThermHvacMode_HEAT
    assert fake_climate._attr_native_target_temperature == vtherm.underlying_entity(0).last_sent_temperature
    vtherm.remove_thermostat()
