# pylint: disable=unused-argument, line-too-long, protected-access, redefined-outer-name, wildcard-import, unused-wildcard-import
"""Test the underlying target modifier offered to the external feature managers: a plugin adjusts the target an over_climate
thermostat sends to each underlying climate, after the device temperature offset."""

import logging
import math
from datetime import datetime, timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant

from vtherm_api import UnderlyingTargetRequest

from custom_components.versatile_thermostat.commons import round_to_nearest
from custom_components.versatile_thermostat.thermostat_climate import ThermostatOverClimate

from .commons import *
from .fake_plugin import FakePluginManager, register_plugin
from .test_keep_regulating_when_stopped import FakeAutoStartStopFactory, _stop

logging.getLogger().setLevel(logging.DEBUG)

CLIMATE = "climate.mock_climate"


class Modifier(FakePluginManager):
    """Records the requests and returns what the class says"""

    result = None

    def adjust_underlying_target(self, request: UnderlyingTargetRequest):
        self.events.append(("target", self.plugin_name, request))
        return self.compute(request)

    def compute(self, request):
        """The adjusted target. None keeps the value"""
        return self.result


class PlusOne(Modifier):
    """Adds one to the proposed target"""

    def compute(self, request):
        return request.target + 1


class Raising(Modifier):
    """Raises"""

    def compute(self, request):
        raise RuntimeError("boom target")


class Invalid(Modifier):
    """Returns a value which is not a finite number"""

    def compute(self, request):
        return math.nan


@pytest.fixture(autouse=True)
def reset_modifier_result():
    """The plugin result is a class attribute shared by the tests: reset it even when a test fails"""
    yield
    Modifier.result = None


async def create_vtherm(hass: HomeAssistant, now: datetime) -> ThermostatOverClimate:
    """A heating over_climate regulated with the device temperature: the device reads 20 and the room 15, so the offset is 5.
    The plugins have to be registered before"""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_CONFIG_USE_DEVICE_TEMP | {CONF_AUTO_REGULATION_DTEMP: 0.5},
    )
    fake_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {})
    vtherm: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    vtherm._set_now(now)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_temperature(temperature=18)
    fake_climate.set_current_temperature(20)
    await send_ext_temperature_change_event(vtherm, 9, now)
    await send_temperature_change_event(vtherm, 15, now)
    return vtherm


async def regulate(vtherm: ThermostatOverClimate, events: list) -> list[float]:
    """Run a forced regulation. Returns the temperatures sent to the underlying climate"""
    events.clear()
    with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await vtherm.async_control_heating(force=True)
    return [c.args[2]["temperature"] for c in mock_service_call.call_args_list if len(c.args) >= 2 and c.args[1] == "set_temperature"]


def requests(events: list) -> list[UnderlyingTargetRequest]:
    """The requests received by the managers"""
    return [e[2] for e in events if e[0] == "target"]


async def test_request_content(hass: HomeAssistant, skip_send_event):
    """The request carries the target of the core, which already has the device offset, and the data it was computed from"""
    events = register_plugin(hass, Modifier, "modifier")
    vtherm = await create_vtherm(hass, datetime.now(tz=get_tz(hass)))

    sent = await regulate(vtherm, events)

    regulated = vtherm.regulated_target_temp
    (request,) = requests(events)
    assert request.climate_entity_id == CLIMATE
    assert request.target == regulated + 5  # device offset 20 - 15
    assert request.requested_target == regulated + 5
    assert request.regulated_temperature == regulated
    assert request.local_temperature == 20
    assert request.room_temperature == 15
    assert request.regulation_step == 0.5
    assert request.command_cause is None
    # None keeps the value of the core
    assert sent == [round_to_nearest(regulated + 5, 0.5)]


async def test_round_and_clamp(hass: HomeAssistant, skip_send_event):
    """The result is rounded to the regulation step and clamped to the limits of the underlying (7..35)"""
    events = register_plugin(hass, Modifier, "modifier")
    vtherm = await create_vtherm(hass, datetime.now(tz=get_tz(hass)))

    for result, expected in [(22.3, 22.5), (22.2, 22.0), (50, 35), (2, 7)]:
        Modifier.result = result
        assert await regulate(vtherm, events) == [expected], result
        assert vtherm._underlyings[0].last_sent_temperature == expected


async def test_managers_are_chained(hass: HomeAssistant, skip_send_event):
    """Each manager receives the value left by the previous one, in the order of the factory names"""
    events = register_plugin(hass, PlusOne, "b_second")
    register_plugin(hass, PlusOne, "a_first", events=events)
    vtherm = await create_vtherm(hass, datetime.now(tz=get_tz(hass)))

    sent = await regulate(vtherm, events)

    core = vtherm.regulated_target_temp + 5
    assert [(e[1], e[2].target) for e in events] == [("a_first", core), ("b_second", core + 1)]
    assert all(r.requested_target == core for r in requests(events))
    assert sent == [round_to_nearest(core + 2, 0.5)]


async def test_failing_or_invalid_manager_is_ignored(hass: HomeAssistant, skip_send_event, caplog):
    """A manager which raises or returns an invalid value is logged, the next one receives the value it had"""
    events = register_plugin(hass, Raising, "a_raising")
    register_plugin(hass, Invalid, "b_invalid", events=events)
    register_plugin(hass, PlusOne, "c_plus", events=events)
    vtherm = await create_vtherm(hass, datetime.now(tz=get_tz(hass)))
    caplog.clear()

    sent = await regulate(vtherm, events)

    core = vtherm.regulated_target_temp + 5
    assert requests(events)[2].target == core
    assert sent == [round_to_nearest(core + 1, 0.5)]
    assert "boom target" in caplog.text
    assert "returned an invalid target" in caplog.text


async def test_not_configured_manager_is_skipped(hass: HomeAssistant, skip_send_event):
    """A plugin which is not configured for this thermostat is not asked"""
    events = register_plugin(hass, PlusOne, "plus", configured=False)
    vtherm = await create_vtherm(hass, datetime.now(tz=get_tz(hass)))

    sent = await regulate(vtherm, events)

    assert requests(events) == []
    assert sent == [round_to_nearest(vtherm.regulated_target_temp + 5, 0.5)]


async def test_not_called_while_stopped(hass: HomeAssistant, skip_send_event):
    """Stopped by auto-start/stop with keep_regulating_when_stopped, the regulation is computed but not sent: the plugin is not asked"""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory(keep_regulating=True))
    events = register_plugin(hass, Modifier, "modifier")
    now = datetime.now(tz=get_tz(hass))
    vtherm = await create_vtherm(hass, now)
    fake_climate = search_entity(hass, CLIMATE, "climate")
    await _stop(vtherm, vtherm.get_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME), fake_climate)

    regulated_before = vtherm.regulated_target_temp
    events.clear()
    now = now + timedelta(minutes=10)
    vtherm._set_now(now)
    with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await send_temperature_change_event(vtherm, 14, now)
        await vtherm.async_control_heating(force=True)

    # the regulation went on, nothing was sent and the plugin was not asked
    assert vtherm.regulated_target_temp > regulated_before
    assert [c for c in mock_service_call.call_args_list if len(c.args) >= 2 and c.args[1] == "set_temperature"] == []
    assert requests(events) == []
