# pylint: disable=unused-argument, line-too-long, protected-access, redefined-outer-name, wildcard-import, unused-wildcard-import, invalid-name, unused-import
"""Preservation: what the over_climate restart fix must not change.

Property 2: outside the restart in heat/cool, the commands sent to the device are the same
before and after the fix. The expected values were observed on the code before the fix.

hypothesis is not installed in this repository: the properties are checked over cases drawn
from a seeded random generator, so the runs are reproducible.
"""
import random
from contextlib import contextmanager
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant, ServiceRegistry, State

from .commons import *
from .const import *
from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.const import COMMAND_CAUSE_UNDERLYING_TRACKING
from custom_components.versatile_thermostat.vtherm_hvac_mode import to_legacy_ha_hvac_mode
from .test_inhibition import CLIMATE, PRESETS, inhibit, switch_entry, valve_entry, climate_entry, uninhibit, heating_switch_vtherm, VALVE
from .test_overclimate_restart_commands import MODES, ClimateCalls, climate_calls, fire_delay, started_vtherm
from .test_setpoint_modifier import FakeSetpointModifierFactory, unregister_fake_modifier_fixture

_RANDOM = random.Random(2310)
# (mode, setpoint) pairs: the mode in heat or cool, the setpoint inside the VTherm range
CASES = [(_RANDOM.choice(MODES), round(_RANDOM.uniform(16, 28), 1)) for _ in range(4)]
OTHER_MODES = [VThermHvacMode_AUTO, VThermHvacMode_DRY, VThermHvacMode_FAN_ONLY]

LONG_RUNNING = [pytest.mark.parametrize("expected_lingering_tasks", [True]), pytest.mark.parametrize("expected_lingering_timers", [True])]


def lingering(func):
    """Allow the pending HA timers and tasks of a VTherm test"""
    for mark in LONG_RUNNING:
        func = mark(func)
    return func


def services(calls: ClimateCalls) -> list[str]:
    """The names of the recorded services, in order"""
    return [service for service, _, _ in calls.summary]


async def running_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, calls: ClimateCalls, mode, setpoint, **extra):
    """An over_climate VTherm in `mode` whose device follows it, with the resend timer elapsed and the calls cleared"""
    vtherm, fake_climate = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode, **extra)
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await vtherm.async_set_temperature(temperature=setpoint)
    await hass.async_block_till_done()
    await fake_climate.async_set_hvac_mode(to_legacy_ha_hvac_mode(mode))
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 10)
    calls.clear()
    return vtherm, fake_climate


##
## 3.1 turn off
##
@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_turn_off_sends_only_off_and_cancels_the_repair(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """Mode then off within the 2 s resend delay: only set_hvac_mode(off) is sent, nothing follows"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await vtherm.async_set_temperature(temperature=setpoint)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 1)
    climate_calls.clear()

    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    await hass.async_block_till_done()
    assert [(service, data["hvac_mode"], blocking) for service, data, blocking in climate_calls.summary] == [("set_hvac_mode", "off", False)]

    climate_calls.clear()
    await fire_delay(hass, vtherm, 10)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


##
## 3.2 mode already applied
##
@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_mode_already_applied_sends_no_mode_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """The device already runs in the requested mode: no hvac_mode command, now or later"""
    vtherm, _ = await running_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint)
    under = vtherm.underlying_entity(0)

    assert await under.set_hvac_mode(mode) is False
    await vtherm.async_set_hvac_mode(mode)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 5)

    assert "set_hvac_mode" not in services(climate_calls)
    assert all("hvac_mode" not in data for _, data, _ in climate_calls.summary)
    vtherm.remove_thermostat()


##
## 3.3 non forced regulation
##
@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_non_forced_regulation_skips_same_value_and_small_change(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """Non forced regulation: nothing sent on the same value, nothing sent below auto_regulation_dtemp, one send above"""
    dtemp = 1.0
    vtherm, _ = await running_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint, **{CONF_AUTO_REGULATION_DTEMP: dtemp})
    under = vtherm.underlying_entity(0)
    # the regulation algorithm is stateful: pin its output so that the guards are the only thing tested
    regulated = round(setpoint + _RANDOM.uniform(-1, 1), 1)
    with patch.object(vtherm._regulation_algo, "calculate_regulated_temperature", return_value=regulated):
        await _check_non_forced_regulation(hass, vtherm, under, climate_calls, dtemp)
    vtherm.remove_thermostat()


async def _check_non_forced_regulation(hass, vtherm, under, climate_calls, dtemp):
    """The guards of the non forced regulation, with a constant regulated temperature"""
    await vtherm._send_regulated_temperature(force=True)
    sent = under.last_sent_temperature
    assert sent is not None
    climate_calls.clear()

    await vtherm._send_regulated_temperature(force=False)
    assert climate_calls.summary == []

    delta = round(_RANDOM.uniform(0.1, 0.9), 1) * _RANDOM.choice([-1, 1])
    under._last_sent_temperature = sent + delta
    await vtherm._send_regulated_temperature(force=False)
    assert climate_calls.summary == []

    under._last_sent_temperature = sent + dtemp + 0.5
    await vtherm._send_regulated_temperature(force=False)
    await hass.async_block_till_done()
    assert [(service, data["temperature"]) for service, data, _ in climate_calls.summary] == [("set_temperature", sent)]
    assert "hvac_mode" not in climate_calls.summary[0][1]


##
## 3.4 overpowering refusal
##
@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_overpowering_refusal_sends_no_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """Power not available: set_hvac_mode returns False, nothing is sent and nothing is scheduled"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    with patch.object(under, "check_overpowering", AsyncMock(return_value=False)):
        assert await under.set_hvac_mode(mode) is False
    await fire_delay(hass, vtherm, 5)

    assert climate_calls.summary == []
    vtherm.remove_thermostat()


##
## 3.5 tracking cause, blocked command, inhibition, hook
##
@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_tracking_budget_exhausted_sends_no_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """An underlying tracking command without budget is dropped"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    with patch.object(vtherm, "_can_send_underlying_tracking_command", return_value=False):
        assert await under.set_hvac_mode(mode, command_cause=COMMAND_CAUSE_UNDERLYING_TRACKING) is False
    await fire_delay(hass, vtherm, 5)

    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_blocked_tracking_command_sends_nothing(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """A blocked set_hvac_mode tracking command is dropped"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    with patch.object(under, "is_command_blocked", return_value=True):
        assert await under.set_hvac_mode(mode, command_cause=COMMAND_CAUSE_UNDERLYING_TRACKING) is False
    await fire_delay(hass, vtherm, 5)

    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_before_hvac_mode_hook_is_called_once_per_accepted_mode(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """The external manager hook receives the entity, the mode, the device state and the cause"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    with patch.object(vtherm.external_manager, "async_before_underlying_hvac_mode", AsyncMock()) as hook:
        assert await under.set_hvac_mode(mode) is True
    hook.assert_awaited_once_with(CLIMATE, mode, "off", None)
    vtherm.remove_thermostat()


@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_inhibited_vtherm_sends_nothing_after_the_stop(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """Inhibition: the stop sends set_hvac_mode(off), then the closed gate lets no climate command through"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, mode)
    await vtherm.async_set_hvac_mode(mode)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 10)
    climate_calls.clear()

    await inhibit(hass, vtherm)
    assert [(service, data["hvac_mode"]) for service, data, _ in climate_calls.summary] == [("set_hvac_mode", "off")]
    climate_calls.clear()

    await vtherm.async_set_temperature(temperature=setpoint)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 5)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


##
## 3.6 follow_underlying_temp_change
##
@lingering
@pytest.mark.parametrize("mode,setpoint", CASES)
async def test_follow_underlying_adopts_the_reported_mode(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint):
    """The device reports off while heat or cool is requested: the mode is adopted and no command goes back to the device"""
    vtherm, _ = await running_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, mode, setpoint)
    under = vtherm.underlying_entity(0)
    vtherm.set_follow_underlying_temp_change(True)
    vtherm._on_external_command_received()
    under._last_off_sent_datetime = None
    old, new = State(CLIMATE, str(mode)), State(CLIMATE, "off")

    with patch.object(vtherm, "update_states", new=AsyncMock()) as update:
        await under._underlying_changed(CLIMATE, new, old)
    await hass.async_block_till_done()
    await fire_delay(hass, vtherm, 5)

    assert vtherm.requested_state.hvac_mode == VThermHvacMode_OFF
    update.assert_awaited_once_with(_command_cause=COMMAND_CAUSE_UNDERLYING_TRACKING)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


##
## 3.7 setpoint modifier with the device off
##
@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("mode", MODES)
async def test_setpoint_modifier_adjusted_temperature_comes_first(hass: HomeAssistant, skip_send_event, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_climate, mode):
    """The adjusted temperature is the first command, as a plain set_temperature, before any mode command"""
    from .test_setpoint_modifier import create_modified_thermostat

    entity, _, _ = await create_modified_thermostat(hass)
    commands: list[tuple[str, dict]] = []

    async def fake_async_call(registry, domain, service, service_data=None, blocking=False, context=None, target=None, return_response=False):
        if domain == "climate" and (service_data or {}).get("entity_id") == "climate.mock_climate":
            commands.append((service, dict(service_data)))

    from homeassistant.core import ServiceRegistry

    with patch.object(ServiceRegistry, "async_call", fake_async_call):
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()

    assert commands[0] == ("set_temperature", {"entity_id": "climate.mock_climate", "temperature": 20})
    assert all(data.get("temperature") != 21 for _, data in commands)
    entity.remove_thermostat()


##
## 3.8 other thermostat types and other modes
##
@lingering
@pytest.mark.parametrize("other_mode", OTHER_MODES)
async def test_other_modes_send_one_mode_command_and_no_resend(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls, other_mode):
    """A mode other than heat or cool is sent alone, with no delayed temperature resend"""
    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, VThermHvacMode_HEAT)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    assert await under.set_hvac_mode(other_mode) is True
    await hass.async_block_till_done()
    assert [(service, data["hvac_mode"], blocking) for service, data, blocking in climate_calls.summary] == [("set_hvac_mode", str(other_mode), False)]

    climate_calls.clear()
    await fire_delay(hass, vtherm, 10)
    assert climate_calls.summary == []
    vtherm.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_over_climate_valve_other_mode_unchanged(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, climate_calls):
    """over_climate with valve regulation: a mode other than heat/cool is sent alone"""
    await create_and_register_mock_number(hass, "mock_opening_degree", "MockOpeningDegree", value=0, min=0, max=100)
    await create_and_register_mock_number(hass, "mock_closing_degree", "MockClosingDegree", value=100, min=0, max=100)
    from .test_inhibition import climate_valve_entry

    vtherm, _ = await started_vtherm(hass, fake_temp_sensor, fake_ext_temp_sensor, VThermHvacMode_HEAT, entry_factory=climate_valve_entry)
    under = vtherm.underlying_entity(0)
    climate_calls.clear()

    assert await under.set_hvac_mode(VThermHvacMode_DRY) is True
    await fire_delay(hass, vtherm, 10)
    assert [(service, data["hvac_mode"]) for service, data, _ in climate_calls.summary] == [("set_hvac_mode", "dry")]
    vtherm.remove_thermostat()


@contextmanager
def spy_climate_calls():
    """Record the climate.* service calls and let every call through, so the mocked devices still react"""
    recorded: list[tuple[str, dict]] = []
    original = ServiceRegistry.async_call

    async def wrapper(registry, domain, service, service_data=None, blocking=False, context=None, target=None, return_response=False):
        if domain == "climate":
            recorded.append((service, dict(service_data or {})))
        return await original(registry, domain, service, service_data, blocking, context, target, return_response)

    with patch.object(ServiceRegistry, "async_call", wrapper):
        yield recorded


@lingering
async def test_over_switch_sends_no_climate_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """over_switch: the heat then off sequence only reaches the switch, never a climate service"""
    with spy_climate_calls() as recorded:
        vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
        await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
        await hass.async_block_till_done()
        await fire_delay(hass, vtherm, 10)
        assert hass.states.get("switch.mock_switch").state == "off"
    assert recorded == []
    vtherm.remove_thermostat()


@lingering
async def test_over_valve_sends_no_climate_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_valve):
    """over_valve: the heat then off sequence only reaches the valve number, never a climate service"""
    with spy_climate_calls() as recorded:
        vtherm = await create_thermostat(hass, valve_entry(), "climate.theovervalvemockname", temps=PRESETS)
        vtherm._set_now(datetime.now(tz=get_tz(hass)))
        fake_temp_sensor.set_native_value(18)
        await hass.async_block_till_done()
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()
        assert float(hass.states.get(VALVE).state) > 0
        await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
        await hass.async_block_till_done()
        await fire_delay(hass, vtherm, 10)
    assert recorded == []
    vtherm.remove_thermostat()
