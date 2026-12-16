# pylint: disable=protected-access, unused-argument, line-too-long

"""The central boiler asks the decider registered through vtherm_api, and falls back to the thresholds."""

import asyncio
import logging
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import UnitOfPower
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed
from vtherm_api import CentralBoilerDeciderAlreadyRegisteredError, CentralBoilerDeciderNotConfiguredError, CentralBoilerDecisionRequest

from custom_components.versatile_thermostat import reload_all_vtherm
from custom_components.versatile_thermostat.const import (
    CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC,
    CONF_CENTRAL_BOILER_ACTIVATION_SRV,
    CONF_CENTRAL_BOILER_DEACTIVATION_SRV,
    CONF_KEEP_ALIVE_BOILER_DELAY_SEC,
    CONF_THERMOSTAT_CENTRAL_CONFIG,
    CONF_THERMOSTAT_TYPE,
    CONF_USE_CENTRAL_BOILER_FEATURE,
    DOMAIN,
    EventType,
)
from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

from custom_components.versatile_thermostat.vtherm_hvac_mode import VThermHvacMode_HEAT
from custom_components.versatile_thermostat.vtherm_preset import VThermPreset

from .commons import FULL_CENTRAL_CONFIG_WITH_BOILER, MockSwitch, create_central_config, register_mock_entity, send_temperature_change_event, wait_for_local_condition
from .test_central_boiler_startup import _create_heating_vtherm

RELAY = "input_boolean.boiler_relay"
POWER_THRESHOLD = 1500
# The demand of the mocked power sensor for each threshold situation: what the thresholds decide
THRESHOLDS = {
    "thresholds OFF (power below)": (0.0, POWER_THRESHOLD, False),
    "thresholds ON (power above)": (2000.0, POWER_THRESHOLD, True),
    "thresholds disabled (0)": (2000.0, 0, False),
}


class FixedDecider:
    """A plugin-style decider giving a fixed answer and keeping the requests it received."""

    def __init__(self, answer: bool | None) -> None:
        self.answer = answer
        self.requests: list[CentralBoilerDecisionRequest] = []

    def decide_central_boiler(self, request: CentralBoilerDecisionRequest) -> bool | None:
        self.requests.append(request)
        return self.answer


async def _ready_boiler(hass: HomeAssistant, *, power: float = 0.0, power_threshold: int = POWER_THRESHOLD, delay: int = 0, keep_alive: int = 0):
    """VT's real API and central boiler manager, ready, with mocked demand sensors and an input_boolean as the relay."""
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"boiler_relay": {}}})
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    manager = api.central_boiler_manager
    manager._central_boiler_entity = MagicMock(entity_id="binary_sensor.central_boiler")
    manager.post_init(
        {
            CONF_CENTRAL_BOILER_ACTIVATION_SRV: f"{RELAY}/input_boolean.turn_on",
            CONF_CENTRAL_BOILER_DEACTIVATION_SRV: f"{RELAY}/input_boolean.turn_off",
            CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: delay,
            CONF_KEEP_ALIVE_BOILER_DELAY_SEC: keep_alive,
        }
    )
    manager._nb_active_device_number_entity = MagicMock(entity_id="sensor.nb", native_value=0, calculate_nb_active_devices=AsyncMock())
    manager._total_power_active_entity = MagicMock(entity_id="sensor.power", native_value=power, native_unit_of_measurement=UnitOfPower.WATT, calculate_total_power=AsyncMock())
    manager._nb_active_device_threshold_number_entity = MagicMock(entity_id="number.nb", native_value=0)
    manager._total_power_active_threshold_number_entity = MagicMock(entity_id="number.power", native_value=power_threshold, native_unit_of_measurement=UnitOfPower.WATT)
    manager._is_ready = True
    return api, manager


def _relay(hass: HomeAssistant) -> str:
    return hass.states.get(RELAY).state


async def _fire_after(hass: HomeAssistant, seconds: int) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds + 1))
    await hass.async_block_till_done()


def _vt_warnings(caplog) -> list:
    """Warnings and errors, except the one Home Assistant's loader writes for every new hass about a custom integration."""
    return [
        record
        for record in caplog.records
        if record.levelno >= logging.WARNING and not (record.name == "homeassistant.loader" and "We found a custom integration" in record.getMessage())
    ]


def _event_lines(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if "NEW EVENT: Central boiler is being turned" in record.getMessage()]


# --- without a decider ---------------------------------------------------------------------------------------------------------------------


async def test_without_a_decider_the_thresholds_decide_and_the_event_line_is_unchanged(hass: HomeAssistant, caplog):
    _, manager = await _ready_boiler(hass, power=2000.0)
    with caplog.at_level(logging.INFO):
        await manager.calculate_central_boiler_state(None)
        manager._total_power_active_entity.native_value = 0.0
        await manager.calculate_central_boiler_state(None)

    on_line, off_line = _event_lines(caplog)
    assert f"Central boiler is being turned on (nb_active= 0/0,total_power= 2000.0/{POWER_THRESHOLD}) ----" in on_line
    assert f"Central boiler is being turned off (nb_active= 0/0,total_power= 0.0/{POWER_THRESHOLD}) ----" in off_line
    assert _relay(hass) == "off" and manager.is_on is False
    assert not _vt_warnings(caplog)


# --- the decider in place of the thresholds ------------------------------------------------------------------------------------------------


async def test_the_decider_heats_although_the_thresholds_would_not_after_the_activation_delay(hass: HomeAssistant, caplog):
    api, manager = await _ready_boiler(hass, delay=30)
    events = []
    hass.bus.async_listen(EventType.CENTRAL_BOILER_EVENT.value, events.append)
    decider = FixedDecider(True)
    with caplog.at_level(logging.INFO):
        api.register_central_boiler_decider(decider)
        await hass.async_block_till_done()
        assert _relay(hass) == "off" and [event.data.get("delayed_activation_sec") for event in events] == [30]
        await _fire_after(hass, 30)

    assert _relay(hass) == "on" and manager.is_on is True
    now = dt_util.now()
    assert manager.was_on_between(now - timedelta(minutes=1), now + timedelta(minutes=1))  # what Auto TPI reads
    assert decider.requests[0] == CentralBoilerDecisionRequest(threshold_decision=False, is_on=None)
    assert len(decider.requests) == 2  # the decision, then the re-check at the end of the delay
    assert f"total_power= 0.0/{POWER_THRESHOLD}) - decided by {__name__}.FixedDecider ----" in _event_lines(caplog)[0]


async def test_the_decider_stops_the_boiler_although_the_thresholds_would_heat(hass: HomeAssistant, caplog):
    api, manager = await _ready_boiler(hass, power=2000.0)
    await manager.calculate_central_boiler_state(None)
    assert _relay(hass) == "on"
    with caplog.at_level(logging.INFO):
        api.register_central_boiler_decider(FixedDecider(False))
        await hass.async_block_till_done()
    assert _relay(hass) == "off" and manager.is_on is False
    assert f"decided by {__name__}.FixedDecider" in _event_lines(caplog)[-1]


@pytest.mark.parametrize("power", [0.0, 2000.0], ids=["thresholds OFF", "thresholds ON"])
@pytest.mark.parametrize("with_request", [True, False], ids=["the decider requests a decision", "no request: the re-check at the end"])
async def test_a_change_of_mind_during_the_activation_delay_cancels_the_activation(hass: HomeAssistant, with_request, power):
    """The decider's OFF during the delay cancels the activation, also when the thresholds would heat."""
    api, manager = await _ready_boiler(hass, delay=30, power=power)
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    assert manager._call_later_handle is not None

    decider.answer = False
    if with_request:
        api.request_central_boiler_decision()
        await hass.async_block_till_done()
        assert manager._call_later_handle is None
    await _fire_after(hass, 30)
    # With a request the OFF decision is applied (a command sent); without, the re-check cancels the activation
    assert _relay(hass) == "off" and manager.is_on is (False if with_request else None)


@pytest.mark.parametrize(("power", "expected"), [(2000.0, "on"), (0.0, "off")])
async def test_an_answer_none_leaves_the_decision_to_the_thresholds(hass: HomeAssistant, caplog, power, expected):
    api, _ = await _ready_boiler(hass, power=power)
    with caplog.at_level(logging.INFO):
        api.register_central_boiler_decider(FixedDecider(None))
        await hass.async_block_till_done()
    assert _relay(hass) == expected
    assert all("decided by" not in line for line in _event_lines(caplog))


# --- a faulty decider: the thresholds decide -----------------------------------------------------------------------------------------------


class RaisingDecider:
    def decide_central_boiler(self, request):
        raise ValueError("plugin bug")


class CoroutineReturningDecider:
    """A plain method that returns a coroutine: the facade accepts it, the core refuses the answer and closes it."""

    def __init__(self) -> None:
        self.coroutine = None

    def decide_central_boiler(self, request):
        async def _answer():
            return True

        self.coroutine = _answer()
        return self.coroutine


@pytest.mark.parametrize(
    ("make_decider", "level", "text"),
    [
        (RaisingDecider, logging.ERROR, "raised ValueError"),
        (lambda: FixedDecider("yes"), logging.WARNING, "which is not a bool"),
        (CoroutineReturningDecider, logging.WARNING, "which is not a bool"),
    ],
    ids=["raises", "answers 'yes'", "returns a coroutine"],
)
@pytest.mark.parametrize(("power", "threshold_decision"), [(0.0, False), (2000.0, True)], ids=["thresholds OFF", "thresholds ON"])
async def test_a_faulty_decider_falls_back_to_the_thresholds_and_is_logged(hass: HomeAssistant, caplog, make_decider, level, text, power, threshold_decision):
    """A faulty plugin must never switch the boiler on (thresholds OFF) nor off (thresholds ON)."""
    api, manager = await _ready_boiler(hass, power=power)
    decider = make_decider()
    with caplog.at_level(logging.INFO):
        api.register_central_boiler_decider(decider)
        await hass.async_block_till_done()
    assert manager.is_on is threshold_decision and _relay(hass) == ("on" if threshold_decision else "off")
    assert [record for record in caplog.records if record.levelno == level and text in record.getMessage()]
    assert all("decided by" not in line for line in _event_lines(caplog))
    if isinstance(decider, CoroutineReturningDecider):
        assert decider.coroutine.cr_frame is None  # closed: no "never awaited" warning


async def test_removing_the_decider_hands_the_boiler_to_the_thresholds_at_once(hass: HomeAssistant, caplog):
    api, manager = await _ready_boiler(hass)
    remove = api.register_central_boiler_decider(FixedDecider(True))
    await hass.async_block_till_done()
    assert _relay(hass) == "on"
    with caplog.at_level(logging.INFO):
        remove()
        await hass.async_block_till_done()
    assert _relay(hass) == "off" and manager.is_on is False
    assert "decided by" not in _event_lines(caplog)[-1]


async def test_a_second_decider_is_refused(hass: HomeAssistant):
    api, _ = await _ready_boiler(hass)
    first = FixedDecider(True)
    api.register_central_boiler_decider(first)
    with pytest.raises(CentralBoilerDeciderAlreadyRegisteredError):
        api.register_central_boiler_decider(FixedDecider(False))
    assert api.get_central_boiler_decider() is first


# --- every trigger of a decision asks the decider ------------------------------------------------------------------------------------------


async def _trigger(hass: HomeAssistant, api, manager, trigger: str) -> None:
    if trigger == "calculation of the listeners":
        await manager.calculate_central_boiler_state(None)
    elif trigger == "start_listening":
        await manager.start_listening(force=True)
    elif trigger == "notify_vtherms_started":
        manager.notify_vtherms_starting()
        await manager.notify_vtherms_started()
    elif trigger == "refresh_active_devices":
        await manager.refresh_active_devices()
    elif trigger == "command entity back (its handler)":
        await manager._on_boiler_command_entity_changed(Event("state_changed", {"new_state": hass.states.get(RELAY)}))
    elif trigger == "request of the decider":
        api.request_central_boiler_decision()
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    "trigger",
    ["calculation of the listeners", "start_listening", "notify_vtherms_started", "refresh_active_devices", "command entity back (its handler)", "request of the decider"],
)
@pytest.mark.parametrize("thresholds", list(THRESHOLDS))
@pytest.mark.parametrize("answer", [True, False], ids=["decider ON", "decider OFF"])
async def test_every_trigger_applies_the_decider_whatever_the_thresholds(hass: HomeAssistant, trigger, thresholds, answer):
    power, power_threshold, _ = THRESHOLDS[thresholds]
    api, manager = await _ready_boiler(hass, power=power, power_threshold=power_threshold)
    manager._is_ready = False  # no decision at registration: the trigger under test decides
    decider = FixedDecider(answer)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    assert decider.requests == []
    if trigger != "start_listening":  # start_listening computes the readiness itself
        manager._is_ready = True

    await _trigger(hass, api, manager, trigger)

    assert decider.requests, "the decider was not asked"
    assert manager.is_on is answer and _relay(hass) == ("on" if answer else "off")
    manager.stop_listening()


# --- ordering: a request never runs inside another decision --------------------------------------------------------------------------------


@pytest.mark.parametrize("delay", [30, 0], ids=["after the activation delay", "immediate activation"])
async def test_a_decider_following_the_relay_is_not_lost_when_the_activation_runs(hass: HomeAssistant, delay):
    """The decider changes its mind when the relay turns on, and requests a decision from a listener of the relay.
    The activation runs from the delay timer, or at once without a delay: the request is decided after it, so the
    OFF is applied."""
    api, manager = await _ready_boiler(hass, delay=delay)
    decider = FixedDecider(True)

    async def relay_changed(event: Event) -> None:
        if event.data["new_state"].state == "on":
            decider.answer = False
            api.request_central_boiler_decision()

    history = []
    unsub_history = async_track_state_change_event(hass, [RELAY], callback(lambda event: history.append(event.data["new_state"].state)))
    unsub = async_track_state_change_event(hass, [RELAY], relay_changed)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    if delay:
        assert history == []  # the activation waits for the delay
        await _fire_after(hass, delay)
    unsub()
    unsub_history()
    assert history == ["on", "off"]
    assert _relay(hass) == "off" and manager.is_on is False


async def test_a_request_is_decided_after_the_call_not_inside_it(hass: HomeAssistant):
    api, _ = await _ready_boiler(hass)
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    asked = len(decider.requests)
    api.request_central_boiler_decision()
    assert len(decider.requests) == asked
    await hass.async_block_till_done()
    assert len(decider.requests) == asked + 1


async def test_a_request_from_another_thread_fails_before_anything_is_scheduled(hass: HomeAssistant):
    api, manager = await _ready_boiler(hass)
    api.register_central_boiler_decider(FixedDecider(True))
    await hass.async_block_till_done()
    decision = manager.decision
    with (
        patch.object(type(decision), "_async_decide_if_ready") as build_coroutine,
        patch.object(hass, "async_create_task") as schedule,
    ):
        with pytest.raises(RuntimeError):
            await hass.async_add_executor_job(api.request_central_boiler_decision)
    build_coroutine.assert_not_called()  # the facade checks the thread before calling the core
    schedule.assert_not_called()


# --- startup, keep-alive -------------------------------------------------------------------------------------------------------------------


async def test_a_decider_registered_before_the_boiler_is_ready_is_asked_when_the_vtherms_have_started(hass: HomeAssistant, caplog):
    api, manager = await _ready_boiler(hass)
    manager._is_ready = False
    decider = FixedDecider(True)
    caplog.clear()  # only what follows the registration counts
    with caplog.at_level(logging.WARNING):
        api.register_central_boiler_decider(decider)
        await hass.async_block_till_done()
    assert not _vt_warnings(caplog)  # a request while not ready is silent
    assert decider.requests == [] and _relay(hass) == "off"

    manager._is_ready = True
    manager.notify_vtherms_starting()
    api.request_central_boiler_decision()
    await hass.async_block_till_done()
    assert decider.requests == [] and _relay(hass) == "off"  # the start-up guard holds every decision

    await manager.notify_vtherms_started()
    await hass.async_block_till_done()
    assert decider.requests and _relay(hass) == "on"


async def test_the_keep_alive_resends_the_decider_command_without_asking_it(hass: HomeAssistant):
    api, manager = await _ready_boiler(hass, keep_alive=60)
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    await manager.start_listening(force=True)  # arms the keep-alive
    await hass.async_block_till_done()
    asked = len(decider.requests)
    calls = []
    hass.bus.async_listen("call_service", callback(lambda event: calls.append(event.data["service"])))
    await _fire_after(hass, 60)
    assert calls == ["turn_on"] and len(decider.requests) == asked
    manager.stop_listening()


# --- with a real central configuration -----------------------------------------------------------------------------------------------------


def _central_entry(hass: HomeAssistant):
    return next(entry for entry in hass.config_entries.async_entries(DOMAIN) if entry.data.get(CONF_THERMOSTAT_TYPE) == CONF_THERMOSTAT_CENTRAL_CONFIG)


async def _real_boiler_with_decider(hass: HomeAssistant, answer: bool):
    pump = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, pump, "switch")
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    await api.init_vtherm_links()
    await hass.async_block_till_done()
    decider = FixedDecider(answer)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    return api, decider, pump


async def test_reloading_every_vtherm_keeps_the_api_and_the_decider(hass: HomeAssistant, init_central_config_with_boiler_fixture):
    api, decider, pump = await _real_boiler_with_decider(hass, True)
    assert pump.is_on and hass.states.get("binary_sensor.central_configuration_central_boiler").state == "on"
    asked = len(decider.requests)
    commands = []
    hass.bus.async_listen("call_service", callback(lambda event: commands.append(event.data["service"]) if event.data["domain"] == "switch" else None))

    await reload_all_vtherm(hass)
    await hass.async_block_till_done()

    assert VersatileThermostatAPI.get_vtherm_api(hass) is api and api.get_central_boiler_decider() is decider
    assert len(decider.requests) > asked and pump.is_on
    assert commands == []  # the state is right: the reload sends nothing


async def test_after_the_central_configuration_is_unloaded_the_decider_is_not_asked_and_the_boiler_keeps_its_state(hass: HomeAssistant, init_central_config_with_boiler_fixture):
    api, decider, pump = await _real_boiler_with_decider(hass, True)
    central_entry = _central_entry(hass)
    assert await hass.config_entries.async_unload(central_entry.entry_id)
    await hass.async_block_till_done()
    asked = len(decider.requests)

    with pytest.raises(CentralBoilerDeciderNotConfiguredError):
        api.request_central_boiler_decision()
    await api.central_boiler_manager.refresh_active_devices()  # a valve thermostat's sleep change still reaches the manager
    await hass.async_block_till_done()
    assert len(decider.requests) == asked
    assert pump.is_on  # the boiler keeps its state: the thresholds (no demand: OFF) do not take the decider's place

    assert await hass.config_entries.async_setup(central_entry.entry_id)
    await hass.async_block_till_done()
    assert len(decider.requests) > asked and pump.is_on  # the re-setup itself asks the decider again


# === Both versions: without a decider and with one ==========================================================================================
# "none": no decider registered, the thresholds decide. "on" / "off": a decider registered with that answer.

VERSIONS = {"without a decider": None, "decider ON": True, "decider OFF": False}


async def _boiler_in_version(hass: HomeAssistant, version: str, **kwargs):
    """A ready boiler; with a decider registered while not ready, so that the test's trigger takes the first decision."""
    api, manager = await _ready_boiler(hass, **kwargs)
    decider = None
    if VERSIONS[version] is not None:
        manager._is_ready = False
        decider = FixedDecider(VERSIONS[version])
        api.register_central_boiler_decider(decider)
        await hass.async_block_till_done()
        manager._is_ready = True
    return api, manager, decider


def _boiler_data(events) -> list[dict]:
    """The boiler part of the CENTRAL_BOILER_EVENT data (the rest describes the binary sensor)."""
    return [{key: value for key, value in event.data.items() if key in ("delayed_activation_sec", "central_boiler")} for event in events]


def _expected(version: str, threshold_decision: bool) -> bool:
    return threshold_decision if VERSIONS[version] is None else VERSIONS[version]


@pytest.mark.parametrize(
    "trigger",
    ["calculation of the listeners", "start_listening", "notify_vtherms_started", "refresh_active_devices", "command entity back (its handler)", "request of the decider"],
)
@pytest.mark.parametrize("thresholds", list(THRESHOLDS))
@pytest.mark.parametrize("version", list(VERSIONS))
async def test_both_versions_every_trigger_decides_as_expected(hass: HomeAssistant, trigger, thresholds, version):
    power, power_threshold, threshold_decision = THRESHOLDS[thresholds]
    api, manager, _ = await _boiler_in_version(hass, version, power=power, power_threshold=power_threshold)
    await _trigger(hass, api, manager, trigger)
    expected = _expected(version, threshold_decision)
    assert manager.is_on is expected and _relay(hass) == ("on" if expected else "off")
    manager.stop_listening()


@pytest.mark.parametrize("thresholds", list(THRESHOLDS))
@pytest.mark.parametrize("version", list(VERSIONS))
async def test_both_versions_the_activation_delay_applies(hass: HomeAssistant, thresholds, version):
    power, power_threshold, threshold_decision = THRESHOLDS[thresholds]
    api, manager, _ = await _boiler_in_version(hass, version, power=power, power_threshold=power_threshold, delay=30)
    events = []
    hass.bus.async_listen(EventType.CENTRAL_BOILER_EVENT.value, events.append)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()  # VT fires its events with hass.bus.fire: delivered at the next loop turn
    expected = _expected(version, threshold_decision)
    if expected:
        assert _relay(hass) == "off" and _boiler_data(events) == [{"delayed_activation_sec": 30}]
    await _fire_after(hass, 30)
    assert _relay(hass) == ("on" if expected else "off")
    if expected:
        assert _boiler_data(events) == [{"delayed_activation_sec": 30}, {"central_boiler": True}]


@pytest.mark.parametrize("version", ["without a decider", "decider ON"])
async def test_both_versions_the_keep_alive_resends_the_last_command(hass: HomeAssistant, version):
    api, manager, decider = await _boiler_in_version(hass, version, power=2000.0, keep_alive=60)
    await manager.start_listening(force=True)
    await hass.async_block_till_done()
    assert _relay(hass) == "on"
    asked = len(decider.requests) if decider else 0
    calls = []
    hass.bus.async_listen("call_service", callback(lambda event: calls.append(event.data["service"])))
    await _fire_after(hass, 60)
    assert calls == ["turn_on"]
    assert (len(decider.requests) if decider else 0) == asked
    manager.stop_listening()


# --- negative, both versions -----------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("version", list(VERSIONS))
async def test_both_versions_nothing_is_decided_while_the_demand_is_unknown(hass: HomeAssistant, version):
    api, manager, decider = await _boiler_in_version(hass, version, power=2000.0)
    manager._total_power_active_entity.native_value = None
    await manager.calculate_central_boiler_state(None)
    api.request_central_boiler_decision()
    await hass.async_block_till_done()
    assert manager.is_on is None and _relay(hass) == "off"
    assert decider is None or decider.requests == []


@pytest.mark.parametrize("version", list(VERSIONS))
async def test_both_versions_nothing_is_decided_while_the_boiler_is_not_ready(hass: HomeAssistant, caplog, version):
    api, manager, decider = await _boiler_in_version(hass, version, power=2000.0)
    manager._is_ready = False
    caplog.clear()  # only what follows the request counts
    with caplog.at_level(logging.WARNING):
        api.request_central_boiler_decision()
        await hass.async_block_till_done()
    assert manager.is_on is None and (decider is None or decider.requests == [])
    assert not _vt_warnings(caplog)  # a request while not ready is silent
    with caplog.at_level(logging.WARNING):
        await manager.calculate_central_boiler_state(None)  # a direct call warns, with or without a decider
    assert manager.is_on is None and "is not ready" in caplog.text


@pytest.mark.parametrize("version", ["without a decider", "decider ON"])
async def test_both_versions_the_activation_waits_for_an_unavailable_command_entity(hass: HomeAssistant, version):
    api, manager, decider = await _boiler_in_version(hass, version, power=2000.0)
    hass.states.async_set(RELAY, "unavailable")
    await manager.calculate_central_boiler_state(None)
    assert manager.is_on is None and manager._waiting_boiler_command_entity_id == RELAY
    asked = len(decider.requests) if decider else 0
    hass.states.async_set(RELAY, "off")  # the command entity comes back
    await hass.async_block_till_done()
    assert manager.is_on is True and _relay(hass) == "on"
    assert decider is None or len(decider.requests) > asked  # the decider is asked again when the entity comes back


@pytest.mark.parametrize("version", ["without a decider", "decider ON"])
async def test_both_versions_a_failing_command_keeps_the_state_and_is_logged(hass: HomeAssistant, caplog, version):
    api, manager, _ = await _boiler_in_version(hass, version, power=2000.0)
    manager.call_service = AsyncMock(side_effect=HomeAssistantError("the relay does not answer"))
    with caplog.at_level(logging.ERROR):
        await manager.calculate_central_boiler_state(None)
    assert manager.is_on is None and "Impossible to activate boiler" in caplog.text


@pytest.mark.parametrize("version", ["without a decider", "decider ON"])
async def test_both_versions_a_central_configuration_without_commands_cannot_be_asked_for_a_decision(hass: HomeAssistant, version):
    api, manager, decider = await _boiler_in_version(hass, version, power=2000.0)
    manager.post_init({})  # no activation or deactivation command
    with pytest.raises(CentralBoilerDeciderNotConfiguredError):
        api.request_central_boiler_decision()
    assert decider is None or decider.requests == []


@pytest.mark.parametrize("version", ["without a decider", "decider ON"])
async def test_both_versions_after_the_central_configuration_is_unloaded(hass: HomeAssistant, init_central_config_with_boiler_fixture, version):
    """Without a decider the manager keeps its own behaviour; with one, the decider is not asked and the boiler keeps its state."""
    pump = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, pump, "switch")
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    await api.init_vtherm_links()
    await hass.async_block_till_done()
    decider = None
    if VERSIONS[version] is not None:
        decider = FixedDecider(VERSIONS[version])
        api.register_central_boiler_decider(decider)
        await hass.async_block_till_done()
    manager = api.central_boiler_manager
    state_before = (manager.is_configured, manager.is_ready, manager.is_on)

    assert await hass.config_entries.async_unload(_central_entry(hass).entry_id)
    await hass.async_block_till_done()
    asked = len(decider.requests) if decider else 0

    assert (manager.is_configured, manager.is_ready) == state_before[:2]  # the manager's own state is not changed
    with pytest.raises(CentralBoilerDeciderNotConfiguredError):
        api.request_central_boiler_decision()
    await manager.refresh_active_devices()
    await hass.async_block_till_done()
    assert (len(decider.requests) if decider else 0) == asked
    # Without a decider the thresholds decide (no demand: OFF); with one, the boiler keeps the state the decider set (ON)
    assert pump.is_on is (VERSIONS[version] is True)


async def test_turning_the_central_boiler_off_with_a_decider_in_charge_sends_nothing_to_the_boiler(hass: HomeAssistant, init_central_config_with_boiler_fixture):
    """The decider keeps the boiler on although the thresholds would not heat. Turning the boiler off in the central
    configuration reloads everything: nothing is sent to the boiler, which is left in the state the core last applied,
    as without a decider. Switching it to the thresholds' OFF would leave it so, with nothing to move it again."""
    api, _, pump = await _real_boiler_with_decider(hass, True)
    assert pump.is_on
    commands = []
    hass.bus.async_listen("call_service", callback(lambda event: commands.append(event.data["service"]) if event.data["domain"] == "switch" else None))
    central_entry = _central_entry(hass)
    data = {key: value for key, value in central_entry.data.items() if key not in (CONF_CENTRAL_BOILER_ACTIVATION_SRV, CONF_CENTRAL_BOILER_DEACTIVATION_SRV)}
    data[CONF_USE_CENTRAL_BOILER_FEATURE] = False
    hass.config_entries.async_update_entry(central_entry, data=data)
    await hass.async_block_till_done()

    assert pump.is_on and commands == []
    with pytest.raises(CentralBoilerDeciderNotConfiguredError):  # the central configuration came back without its boiler
        api.request_central_boiler_decision()
    await api.central_boiler_manager.refresh_active_devices()  # a later decision sends nothing either
    await hass.async_block_till_done()
    assert pump.is_on and commands == []


async def test_without_a_decider_the_api_is_dropped_with_the_last_entry(hass: HomeAssistant, init_central_config_with_boiler_fixture):
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    await reload_all_vtherm(hass)
    await hass.async_block_till_done()
    assert VersatileThermostatAPI.get_vtherm_api(hass) is not api


# --- negative, with a decider ------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("not_a_decider", [None, object(), FixedDecider, "decider"], ids=["None", "an object", "a class", "a string"])
async def test_registering_what_is_not_a_decider_through_vt_is_refused_and_the_thresholds_still_decide(hass: HomeAssistant, not_a_decider):
    api, manager = await _ready_boiler(hass, power=2000.0)
    with pytest.raises(TypeError):
        api.register_central_boiler_decider(not_a_decider)
    await manager.calculate_central_boiler_state(None)
    assert api.get_central_boiler_decider() is None and _relay(hass) == "on"


class _BaseExceptionForTest(BaseException):
    """A BaseException that is neither an Exception nor a cancellation of the event loop."""


@pytest.mark.parametrize("exception", [asyncio.CancelledError(), _BaseExceptionForTest()], ids=["CancelledError", "another BaseException"])
async def test_a_base_exception_of_the_decider_is_not_caught_as_for_every_plugin_call(hass: HomeAssistant, exception):
    """VT catches Exception around plugin calls, not BaseException: such an exception leaves the decision."""
    api, manager = await _ready_boiler(hass, power=2000.0)
    manager._is_ready = False

    class RaisesBase:
        def decide_central_boiler(self, request):
            raise exception

    api.register_central_boiler_decider(RaisesBase())
    await hass.async_block_till_done()
    manager._is_ready = True
    with pytest.raises(type(exception)):
        await manager.calculate_central_boiler_state(None)
    assert manager.is_on is None


async def test_a_decider_requesting_from_inside_its_answer_is_refused_and_the_thresholds_decide(hass: HomeAssistant, caplog):
    """Forbidden by the contract: the request raises inside the answer, the decision falls back to the thresholds
    (logged), and no decision is queued, so no chain of decisions starts."""
    api, manager = await _ready_boiler(hass, power=2000.0)  # the thresholds say ON, the decider OFF
    calls = {"n": 0}

    class Requests:
        def decide_central_boiler(self, request):
            calls["n"] += 1
            if calls["n"] <= 10:  # bounded, so that a chain would end and fail the assertions instead of hanging
                api.request_central_boiler_decision()
            return False

    with caplog.at_level(logging.ERROR):
        api.register_central_boiler_decider(Requests())
        await hass.async_block_till_done()
    asked = calls["n"]
    assert 1 <= asked < 10 and _relay(hass) == "on" and manager.is_on is True
    assert "cannot be requested while the decider answers" in caplog.text
    await hass.async_block_till_done()
    assert calls["n"] == asked


async def test_a_decider_removing_itself_from_inside_its_answer_hands_the_boiler_to_the_thresholds(hass: HomeAssistant, caplog):
    """Forbidden by the contract: the registration is removed, the request of the removal raises inside the answer,
    so the thresholds decide at once (ON here) instead of the decider's last answer."""
    api, manager = await _ready_boiler(hass, power=2000.0)
    decider = FixedDecider(False)
    remove = api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    assert _relay(hass) == "off"

    class RemovesItself:
        def decide_central_boiler(self, request):
            remove()
            return False

    decider.decide_central_boiler = RemovesItself().decide_central_boiler
    with caplog.at_level(logging.ERROR):
        api.request_central_boiler_decision()
        await hass.async_block_till_done()
    assert api.get_central_boiler_decider() is None
    assert _relay(hass) == "on" and manager.is_on is True
    assert "cannot be requested while the decider answers" in caplog.text


async def test_a_decider_removing_itself_and_answering_anyway_is_not_obeyed(hass: HomeAssistant, caplog):
    """Forbidden by the contract: the decider removes its registration while answering, catches the refused request
    and still answers OFF. Its answer is not applied: the thresholds decide at once (ON here), as on any removal."""
    api, manager = await _ready_boiler(hass, power=2000.0)
    decider = FixedDecider(False)
    remove = api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    assert _relay(hass) == "off"

    def removes_itself_and_answers(request):
        try:
            remove()
        except RuntimeError:
            pass
        return False

    decider.decide_central_boiler = removes_itself_and_answers
    with caplog.at_level(logging.WARNING):
        api.request_central_boiler_decision()
        await hass.async_block_till_done()
    assert api.get_central_boiler_decider() is None
    assert _relay(hass) == "on" and manager.is_on is True
    assert "removed its registration while answering" in caplog.text


async def test_rapid_changes_of_mind_end_with_the_last_answer(hass: HomeAssistant):
    api, manager = await _ready_boiler(hass)
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)
    for answer in (False, True, False, True, False):
        decider.answer = answer
        api.request_central_boiler_decision()
    await hass.async_block_till_done()
    assert _relay(hass) == "off" and manager.is_on is False


# === Request content, unload, startup, waiting command entity, real VTherm ====================================================================


async def test_the_request_carries_the_threshold_decision_and_the_state_the_core_applied(hass: HomeAssistant):
    api, manager = await _ready_boiler(hass, delay=30)
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    await _fire_after(hass, 30)
    assert decider.requests[0] == CentralBoilerDecisionRequest(threshold_decision=False, is_on=None)
    assert decider.requests[1] == CentralBoilerDecisionRequest(threshold_decision=False, is_on=None)  # unchanged during the delay
    assert _relay(hass) == "on"

    manager._total_power_active_entity.native_value = 2000.0
    api.request_central_boiler_decision()
    await hass.async_block_till_done()
    assert decider.requests[-1] == CentralBoilerDecisionRequest(threshold_decision=True, is_on=True)


def _unload_central_configuration(manager) -> None:
    """What VT does to the boiler manager when the central configuration is unloaded (__init__.async_unload_entry)."""
    manager.stop_listening()
    manager.decision.central_configuration_changed(loaded=False)


@pytest.mark.parametrize(("version", "expected"), [("without a decider", "off"), ("decider ON", "on")])
async def test_both_versions_a_decision_while_the_central_configuration_is_unloaded(hass: HomeAssistant, version, expected):
    """The boiler is on and the demand drops while the central configuration is unloaded. Without a decider the
    thresholds decide as always (OFF); with one, the boiler keeps the state it set (ON)."""
    api, manager, decider = await _boiler_in_version(hass, version, power=2000.0)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert _relay(hass) == "on"
    asked = len(decider.requests) if decider else 0

    _unload_central_configuration(manager)
    manager._total_power_active_entity.native_value = 0.0
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert _relay(hass) == expected and (len(decider.requests) if decider else 0) == asked


async def test_a_decider_holding_the_boiler_off_against_the_thresholds_keeps_it_off_while_unloaded(hass: HomeAssistant):
    api, manager = await _ready_boiler(hass, power=2000.0)  # the thresholds say ON
    api.register_central_boiler_decider(FixedDecider(False))
    await hass.async_block_till_done()
    assert _relay(hass) == "off" and manager.is_on is False

    _unload_central_configuration(manager)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert _relay(hass) == "off" and manager.is_on is False


async def test_while_unloaded_with_an_unknown_boiler_state_nothing_is_sent(hass: HomeAssistant):
    """The core has not commanded the boiler yet (is_on None): while the central configuration is unloaded with a
    decider registered, no command is sent, even though the thresholds say ON."""
    api, manager = await _ready_boiler(hass, power=2000.0)
    manager._is_ready = False
    api.register_central_boiler_decider(FixedDecider(False))
    await hass.async_block_till_done()
    manager._is_ready = True
    calls = []
    hass.bus.async_listen("call_service", callback(lambda event: calls.append(event.data["service"]) if event.data["domain"] == "input_boolean" else None))

    _unload_central_configuration(manager)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert calls == [] and manager.is_on is None and _relay(hass) == "off"


@pytest.mark.parametrize("version", ["without a decider", "decider ON"])
async def test_both_versions_a_pending_activation_when_the_central_configuration_is_unloaded(hass: HomeAssistant, version):
    """Without a decider, a pending activation still fires after the unload (the manager's own behaviour). With a decider,
    the re-check at the end of the delay does not ask it: the boiler state is still unknown, so the thresholds (OFF here)
    cancel the activation."""
    power = 2000.0 if version == "without a decider" else 0.0
    api, manager, decider = await _boiler_in_version(hass, version, power=power, delay=30)
    await manager.calculate_central_boiler_state(None)
    assert manager._call_later_handle is not None
    state_before = (manager.is_configured, manager.is_ready, manager.is_on)
    asked = len(decider.requests) if decider else 0

    _unload_central_configuration(manager)
    assert (manager.is_configured, manager.is_ready, manager.is_on) == state_before and manager._call_later_handle is not None

    await _fire_after(hass, 30)
    if decider is None:
        assert _relay(hass) == "on"  # the manager's own behaviour
    else:
        assert _relay(hass) == "off" and len(decider.requests) == asked


async def test_a_request_queued_before_the_unload_is_not_decided_after_it(hass: HomeAssistant):
    """The plugin's request must not make the core decide anything after the unload (the thresholds say ON here)."""
    api, manager = await _ready_boiler(hass, power=2000.0)
    manager._is_ready = False
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    manager._is_ready = True
    api.request_central_boiler_decision()
    _unload_central_configuration(manager)  # before the queued decision runs
    await hass.async_block_till_done()
    assert decider.requests == [] and manager.is_on is None and _relay(hass) == "off"


async def test_a_decider_registered_before_the_central_configuration_exists_is_asked_once_it_is_set_up(hass: HomeAssistant):
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)  # VT is loaded, its central configuration not yet
    await hass.async_block_till_done()
    assert decider.requests == []
    with pytest.raises(CentralBoilerDeciderNotConfiguredError):
        api.request_central_boiler_decision()

    pump = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, pump, "switch")
    await create_central_config(hass, FULL_CENTRAL_CONFIG_WITH_BOILER)
    await api.init_vtherm_links()
    await hass.async_block_till_done()
    assert decider.requests and pump.is_on


@pytest.mark.parametrize("answer_while_waiting", [True, False], ids=["still ON", "changes its mind to OFF"])
async def test_an_activation_waiting_for_the_command_entity_applies_the_current_answer(hass: HomeAssistant, answer_while_waiting):
    api, manager = await _ready_boiler(hass, delay=30)
    decider = FixedDecider(True)
    api.register_central_boiler_decider(decider)
    await hass.async_block_till_done()
    hass.states.async_set(RELAY, "unavailable")
    await _fire_after(hass, 30)
    assert manager._waiting_boiler_command_entity_id == RELAY and manager.is_on is None

    decider.answer = answer_while_waiting
    hass.states.async_set(RELAY, "off")  # the command entity comes back
    await hass.async_block_till_done()
    assert manager.is_on is answer_while_waiting and _relay(hass) == ("on" if answer_while_waiting else "off")


@pytest.mark.parametrize("version", list(VERSIONS))
async def test_both_versions_a_demand_sensor_state_change_reaches_the_decision_through_the_listener(hass: HomeAssistant, version):
    api, manager, decider = await _boiler_in_version(hass, version, power=0.0)
    await manager.start_listening(force=True)
    await hass.async_block_till_done()
    manager._total_power_active_entity.native_value = 2000.0  # what the power sensor computed
    hass.states.async_set("sensor.power", "2000")  # its state change: the manager's listener decides
    await hass.async_block_till_done()
    expected = _expected(version, True)
    assert manager.is_on is expected and _relay(hass) == ("on" if expected else "off")
    manager.stop_listening()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_with_a_real_vtherm_the_decider_overrides_its_demand_and_removing_it_restores_the_thresholds(
    hass: HomeAssistant, init_central_config_with_boiler_fixture, fake_underlying_switch, expected_lingering_timers
):
    """A real over_switch VTherm asks for heat (the thresholds say ON); the decider says OFF; then it is removed."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    manager = api.central_boiler_manager
    hass.states.async_set("sensor.mock_temp_sensor", "10")
    hass.states.async_set("sensor.mock_ext_temp_sensor", "5")
    pump = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, pump, "switch")
    await hass.async_block_till_done()
    remove = api.register_central_boiler_decider(FixedDecider(False))
    entity = await _create_heating_vtherm(hass, fake_underlying_switch)
    manager._set_total_power_active_threshold(100)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)
    await send_temperature_change_event(entity, 10, dt_util.now())
    await hass.async_block_till_done()
    assert manager.is_nb_active_active_for_boiler_exceeded or manager.is_total_power_active_for_boiler_exceeded  # the thresholds say ON
    assert not pump.is_on and manager.is_on is not True

    remove()
    await wait_for_local_condition(lambda: manager.is_on is True)
    assert pump.is_on
    entity.remove_thermostat()
