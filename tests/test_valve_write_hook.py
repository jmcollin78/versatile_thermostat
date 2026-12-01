# pylint: disable=unused-argument, line-too-long, protected-access, too-many-lines, redefined-outer-name, wildcard-import, unused-wildcard-import, invalid-name
"""Test the valve write hook offered to the external feature managers: a plugin changes the opening degree of a
valve-regulation underlying before it is written, or writes the valve itself."""

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant

from vtherm_api import ValveCommand, ValveCommandCause, ValveWriteDecision, ValveWriteRequest

from .commons import *
from .const import *
from .fake_plugin import FakePluginManager, register_plugin
from .test_inhibition import CLIMATE, CLOSING, OPENING, heating_climate_valve_vtherm, inhibit, uninhibit
from .test_underlying_hooks import commands, record_services

logging.getLogger().setLevel(logging.DEBUG)


class RecordingManager(FakePluginManager):
    """Records the requests and the after commands. Subclasses define what the decision is"""

    def decision(self, request: ValveWriteRequest):
        """The decision of the manager. None: leave the value unchanged"""
        return None

    async def async_before_valve_write(self, request: ValveWriteRequest):
        if not self.enabled:
            return None
        self.events.append(("before_valve", self.plugin_name, request))
        return self.decision(request)

    async def async_after_valve_command(self, command: ValveCommand):
        if self.enabled:
            self.events.append(("after_valve", command))


class PlusTen(RecordingManager):
    """Adds 10 to the proposed opening"""

    def decision(self, request):
        return ValveWriteDecision(opening_degree=request.opening_degree + 10)


class Doubler(RecordingManager):
    """Doubles the proposed opening"""

    def decision(self, request):
        return ValveWriteDecision(opening_degree=request.opening_degree * 2)


class Handler(RecordingManager):
    """Writes the valve itself"""

    settle = None
    final = None

    def decision(self, request):
        return ValveWriteDecision(opening_degree=self.final, handled=True, settle_sec=self.settle)


class SlowHandler(Handler):
    """Announces a long sequence"""

    settle = 30.0


class FinalHandler(Handler):
    """Writes the valve itself and tells the value the valve will end at"""

    final = 77


class Fixed(RecordingManager):
    """Proposes a fixed value, which can be invalid"""

    value = 55

    def decision(self, request):
        return ValveWriteDecision(opening_degree=self.value)


class Raising(RecordingManager):
    """Raises"""

    async def async_before_valve_write(self, request):
        if self.enabled:
            raise RuntimeError("boom write")


def written(events: list, entity_id: str) -> list:
    """The values written by the core to a number entity"""
    return [e[4]["value"] for e in events if e[0] == "service" and e[3] == entity_id]


def requests(events: list) -> list[ValveWriteRequest]:
    """The valve write requests received by the managers"""
    return [e[2] for e in events if e[0] == "before_valve"]


async def start(hass: HomeAssistant, fake_temp_sensor, events: list):
    """Create the VTherm heating with the plugin still passive, then let the plugin act. Returns what heating_climate_valve_vtherm returns"""
    result = await heating_climate_valve_vtherm(hass, fake_temp_sensor)
    for manager in result[0].external_manager:
        manager.enabled = True
    events.clear()
    return result


async def send(hass: HomeAssistant, under, events: list, value: int = 50, cause: ValveCommandCause = ValveCommandCause.REGULATION):
    """Send a percent open to the valve and record the number writes"""
    events.clear()
    with record_services(events):
        await under.send_percent_open(value, cause=cause)
        await hass.async_block_till_done()


async def test_chain_order_and_modification(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """The managers are called in the order they were registered, each one receives the value left by the previous one"""
    events = register_plugin(hass, PlusTen, "a_first")
    register_plugin(hass, Doubler, "b_second", events=events)
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]

    await send(hass, under, events, 20, cause=ValveCommandCause.REPAIR)

    first, second = requests(events)
    assert [e[1] for e in events if e[0] == "before_valve"] == ["a_first", "b_second"]
    core_value = first.requested_opening_degree
    assert first.opening_degree == core_value
    assert second.opening_degree == core_value + 10
    assert second.requested_opening_degree == core_value
    assert first.percent_open == 20
    assert first.cause == ValveCommandCause.REPAIR
    assert first.climate_entity_id == CLIMATE
    assert first.opening_degree_entity_id == OPENING
    assert first.closing_degree_entity_id == CLOSING
    assert first.max_opening_degree == 100
    assert first.hvac_mode == "heat"

    final = min(100, (core_value + 10) * 2)
    assert written(events, OPENING) == [final]
    assert written(events, CLOSING) == [100 - final]
    assert under.last_sent_opening_value == final
    assert float(hass.states.get(OPENING).state) == final


async def test_bounds_and_rounding(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """The value of a manager is clamped to 0..max_opening_degree and rounded to an integer"""
    events = register_plugin(hass, Fixed, "fixed")
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]
    under._max_opening_degree = 80

    for proposed, expected in [(150, 80), (-5, 0), (40.6, 41), (79.4, 79), (80, 80)]:
        Fixed.value = proposed
        await send(hass, under, events, 50)
        assert written(events, OPENING) == [expected], proposed
        assert written(events, CLOSING) == [100 - expected], proposed
        assert isinstance(written(events, OPENING)[0], int)
        assert under.last_sent_opening_value == expected
    Fixed.value = 55


async def test_invalid_value_is_ignored(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, caplog):
    """A value which is not a finite number is ignored, the previous value is kept"""
    events = register_plugin(hass, Fixed, "fixed")
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]

    for invalid in (float("nan"), float("inf"), "30", True):
        Fixed.value = invalid
        caplog.clear()
        await send(hass, under, events, 50)
        request = requests(events)[0]
        assert written(events, OPENING) == [request.requested_opening_degree], invalid
        assert "invalid opening degree" in caplog.text
    Fixed.value = 55


async def test_exception_is_isolated(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, caplog):
    """A failing manager is logged: the next one still receives the value, and the core writes it"""
    events = register_plugin(hass, Raising, "a_raising")
    register_plugin(hass, PlusTen, "b_good", events=events)
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]

    await send(hass, under, events, 50)

    good_request = [e[2] for e in events if e[0] == "before_valve" and e[1] == "b_good"][0]
    assert good_request.opening_degree == good_request.requested_opening_degree
    assert written(events, OPENING) == [min(100, good_request.requested_opening_degree + 10)]
    assert "boom write" in caplog.text


async def test_handled_writes_nothing_and_updates_last_sent(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """handled: the core writes neither the opening nor the closing degree but remembers the value, with the time of the command"""
    # the managers are called in the alphabetical order of their names
    events = register_plugin(hass, FinalHandler, "a_handler")
    register_plugin(hass, PlusTen, "b_after", events=events)
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]
    state_before = hass.states.get(OPENING).state
    now = vtherm.now

    await send(hass, under, events, 50)

    assert written(events, OPENING) == []
    assert written(events, CLOSING) == []
    assert hass.states.get(OPENING).state == state_before
    # the chain stops at the handler
    assert [e[1] for e in events if e[0] == "before_valve"] == ["a_handler"]
    assert under.last_sent_opening_value == 77
    assert under._last_command_sent_datetime == now
    command = commands(events, "after_valve")[0]
    assert command.opening_degree == 77
    assert command.written_by_plugin is True
    assert command.requested_opening_degree == requests(events)[0].requested_opening_degree


async def test_repair_waits_settle_sec(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """A long sequence announced by the plugin delays the repair"""
    events = register_plugin(hass, SlowHandler, "handler")
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]
    await send(hass, under, events, 50)
    now = vtherm.now

    vtherm._set_now(now + timedelta(seconds=10))
    assert await under.check_and_repair() is False
    vtherm._set_now(now + timedelta(seconds=29))
    assert await under.check_and_repair() is False
    vtherm._set_now(now + timedelta(seconds=31))
    assert await under.check_and_repair() is True


async def test_settle_sec_is_reset_by_the_next_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """The settle time of a command does not apply to the next one"""

    class OnceSlow(Handler):
        """Announces a long sequence only the first time"""

        calls = 0

        def decision(self, request):
            OnceSlow.calls += 1
            return ValveWriteDecision(handled=True, settle_sec=30.0 if OnceSlow.calls == 1 else None)

    events = register_plugin(hass, OnceSlow, "once")
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]
    OnceSlow.calls = 0
    await send(hass, under, events, 50)
    await send(hass, under, events, 60)
    now = vtherm.now
    # the plugin wrote nothing: the valve drifted from the last sent value
    assert under.current_valve_opening != under.last_sent_opening_value
    # the 30 s of the first command no longer apply: the default delay does
    vtherm._set_now(now + timedelta(seconds=1))
    assert await under.check_and_repair() is False
    vtherm._set_now(now + timedelta(seconds=2, milliseconds=100))
    assert await under.check_and_repair() is True


async def test_after_valve_command_fields_when_the_core_writes(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """requested_opening_degree holds the value of the core when a manager changed it, written_by_plugin is False"""
    events = register_plugin(hass, PlusTen, "plus")
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]

    # 100 %: the core value is already the maximum and the manager value is clamped back to it
    await send(hass, under, events, 100)
    command = commands(events, "after_valve")[0]
    assert command.opening_degree == 100
    assert command.requested_opening_degree is None
    assert command.written_by_plugin is False

    await send(hass, under, events, 30)
    command = commands(events, "after_valve")[0]
    core_value = requests(events)[0].requested_opening_degree
    assert command.opening_degree == core_value + 10
    assert command.closing_degree == 100 - (core_value + 10)
    assert command.requested_opening_degree == core_value
    assert command.written_by_plugin is False
    assert command.percent_open == 30


async def test_not_called_when_the_gate_blocks_the_write(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """The inhibition gate blocks everything: no hook, no write"""
    events = register_plugin(hass, Handler, "handler")
    vtherm, _, _, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]
    await inhibit(hass, vtherm, True)

    await send(hass, under, events, 70)

    assert events == []
    assert under._repair_wait_sec is None
    await uninhibit(hass, vtherm)


async def test_inhibition_resync_compares_with_the_final_value(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """After an inhibition the valve is expected at the final value of the plugin, not at the one of the core"""
    events = register_plugin(hass, PlusTen, "plus")
    vtherm, _, opening, _ = await start(hass, fake_temp_sensor, events)
    under = vtherm._underlyings_valve_regulation[0]

    under._percent_open = 30
    await send(hass, under, events, 30)
    final = under.last_sent_opening_value
    core_value = requests(events)[0].requested_opening_degree
    assert final == core_value + 10
    assert float(hass.states.get(OPENING).state) == final

    # the valve is where the plugin left it: the percent is kept
    await under.async_inhibition_resync()
    assert under._percent_open == 30

    # the valve is where the core would have put it: it drifted, a resend is forced
    opening.set_native_value(core_value)
    await hass.async_block_till_done()
    await under.async_inhibition_resync()
    assert under._percent_open is None

