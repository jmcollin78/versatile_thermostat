# pylint: disable=unused-argument, line-too-long, protected-access, redefined-outer-name, wildcard-import, unused-wildcard-import
"""Tests of the optional runtime contracts offered to plugins that observe and drive over_climate underlyings.

Covers the requested-state variation runtime, the underlying diagnostics, the
underlying observations, the external commands, the external demands with their
induced command reports, and the timed-preset expiration holds.
"""

import logging
import time
from unittest.mock import AsyncMock, PropertyMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from vtherm_api import (
    ExternalCommandInfo,
    ExternalCommandKind,
    ExternalCommandSource,
    ExternalDemand,
    ExternalDemandStatus,
    InterfacePresetExpirationHold,
    InterfaceUnderlyingDiagnosticsRuntime,
    InterfaceVariationRuntime,
    UnderlyingCommandReport,
    UnderlyingCommandOutcome,
    UnderlyingCommandKind,
    UnderlyingObservation,
    UnderlyingObservationKind,
)

from .commons import *
from .const import *
from .fake_plugin import FakePluginManager, register_plugin
from .test_inhibition import CLIMATE, PRESETS, climate_entry, heating_climate_valve_vtherm, heating_climate_vtherm, heating_switch_vtherm, switch_entry

logging.getLogger().setLevel(logging.DEBUG)


##
## Variation runtime
##
async def test_variation_runtime_tracks_requested_state(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """The requested members and the revision follow real changes of the requested state only."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    assert isinstance(vtherm, InterfaceVariationRuntime)
    assert vtherm.requested_preset == "comfort"
    revision = vtherm.intention_revision

    await vtherm.async_set_temperature(temperature=20.5)
    assert vtherm.requested_target_temperature == 20.5
    assert vtherm.requested_preset == "none"
    assert vtherm.intention_revision > revision

    revision = vtherm.intention_revision
    await vtherm.async_set_temperature(temperature=20.5)
    vtherm.requested_state.force_changed()
    await vtherm.async_request_state_refresh()
    assert vtherm.intention_revision == revision


async def test_runtime_hold_is_released_only_by_real_intention_changes(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """A recalculation preserves the hold; an actual requested-state mutation releases it."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    assert isinstance(vtherm, InterfacePresetExpirationHold)
    token = await vtherm.async_hold_preset_expiration("observer", 5)
    await vtherm.async_request_state_refresh()
    assert token in vtherm._timed_preset_manager._expiration_holds
    await vtherm.async_set_temperature(temperature=20.5)
    assert vtherm._timed_preset_manager._expiration_holds == {}
    await vtherm.async_release_preset_expiration(token)


##
## Fake plugin managers
##
class ObserverManager(FakePluginManager):
    """Records the observations, the external commands and the command reports"""

    async def async_on_underlying_observed(self, observation: UnderlyingObservation):
        self.events.append(("observed", observation))

    async def async_on_external_command(self, info: ExternalCommandInfo):
        self.events.append(("command", info))

    async def async_on_underlying_command_sent(self, report: UnderlyingCommandReport):
        self.events.append(("report", report))


def of_kind(events: list, kind: str) -> list:
    """The payloads of one recorded kind"""
    return [payload for recorded_kind, payload in events if recorded_kind == kind]


async def device_reports(hass: HomeAssistant, state: str | None = None, **attributes):
    """The underlying climate delivers a new state, keeping its other attributes"""
    current = hass.states.get(CLIMATE)
    hass.states.async_set(CLIMATE, state or current.state, {**current.attributes, **attributes})
    await hass.async_block_till_done()


##
## Underlying diagnostics and observations
##
async def test_underlying_diagnostics_copy_the_facts(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """One immutable copy per underlying climate; a switch thermostat has none."""
    vtherm, _ = await heating_climate_vtherm(hass, fake_temp_sensor)
    assert isinstance(vtherm, InterfaceUnderlyingDiagnosticsRuntime)

    (diagnostic,) = vtherm.underlying_diagnostics
    under = vtherm._underlyings[0]
    assert diagnostic.entity_id == CLIMATE
    assert diagnostic.commanded_hvac_mode == "heat"
    assert diagnostic.observed_hvac_mode == "heat"
    assert diagnostic.last_sent_temperature == under.last_sent_temperature
    assert diagnostic.min_temp == 15 and diagnostic.max_temp == 30
    assert diagnostic.is_initialized and diagnostic.is_available

    snapshot = vtherm.underlying_diagnostics[0]

    await device_reports(hass, temperature=45)
    assert vtherm.underlying_diagnostics[0].observed_target_temperature is None
    # The previously read diagnostic is a copy of the facts, not a live view
    assert snapshot.observed_target_temperature == under.last_sent_temperature
    assert snapshot.is_available is True

    await device_reports(hass, STATE_UNAVAILABLE)
    assert vtherm.underlying_diagnostics[0].is_available is False
    assert snapshot.is_available is True


async def test_underlying_diagnostics_empty_without_climate(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    assert vtherm.underlying_diagnostics == ()


async def test_observations_carry_delivered_values(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Each changed attribute is one observation with the delivered values and the core context."""
    events = register_plugin(hass, ObserverManager)
    vtherm, _ = await heating_climate_vtherm(hass, fake_temp_sensor)
    events.clear()

    await device_reports(hass, temperature=22.5)
    (observation,) = of_kind(events, "observed")
    assert observation.kind == UnderlyingObservationKind.TARGET_TEMPERATURE
    assert observation.new_value == 22.5
    assert observation.observed_target_temperature == 22.5
    assert observation.observed_hvac_mode == "heat"
    assert observation.is_initialized is True
    assert observation.intention_revision == vtherm.intention_revision
    assert observation.last_sent_temperature == vtherm._underlyings[0].last_sent_temperature
    events.clear()

    # Out of range: still observed, filtered context
    await device_reports(hass, temperature=45)
    (observation,) = of_kind(events, "observed")
    assert observation.new_value == 45 and observation.observed_target_temperature is None
    events.clear()

    # Mode and action in one state change: exactly one observation per changed attribute
    await device_reports(hass, HVACMode.COOL, hvac_action=HVACAction.COOLING)
    observations = of_kind(events, "observed")
    assert [observation.kind for observation in observations] == [
        UnderlyingObservationKind.HVAC_MODE,
        UnderlyingObservationKind.HVAC_ACTION,
    ]
    assert [observation.new_value for observation in observations] == [HVACMode.COOL, HVACAction.COOLING]
    assert all(observation.observed_hvac_mode == HVACMode.COOL for observation in observations)
    events.clear()

    # An unchanged state change produces no observation at all
    await device_reports(hass, HVACMode.COOL, hvac_action=HVACAction.COOLING)
    assert of_kind(events, "observed") == []


async def test_observations_for_unavailable_and_removed(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Losing an underlying always produces an observation."""
    events = register_plugin(hass, ObserverManager)
    await heating_climate_vtherm(hass, fake_temp_sensor)
    events.clear()

    await device_reports(hass, STATE_UNAVAILABLE)
    (observation,) = of_kind(events, "observed")
    assert observation.kind == UnderlyingObservationKind.AVAILABILITY
    assert observation.new_value == STATE_UNAVAILABLE and observation.observed_hvac_mode is None
    events.clear()

    hass.states.async_remove(CLIMATE)
    await hass.async_block_till_done()
    (observation,) = of_kind(events, "observed")
    assert observation.kind == UnderlyingObservationKind.REMOVED and observation.new_value is None

    events.clear()
    hass.states.async_set(CLIMATE, HVACMode.HEAT, {ATTR_TEMPERATURE: 21})
    await hass.async_block_till_done()
    (observation,) = of_kind(events, "observed")
    assert observation.kind == UnderlyingObservationKind.AVAILABILITY
    assert observation.observed_target_temperature == 21


async def test_no_observation_before_initialization_nor_unconfigured(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Nothing is observed before the underlying is initialized; an unconfigured manager receives nothing."""
    events = register_plugin(hass, ObserverManager)
    unconfigured = register_plugin(hass, ObserverManager, name="unconfigured_plugin", configured=False)
    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {}, fan_modes=["low", "medium", "high", "auto"])
    # An unavailable underlying leaves the thermostat uninitialized, which opens the pre-initialization period
    await device_reports(hass, STATE_UNAVAILABLE)
    vtherm = await create_thermostat(hass, climate_entry(), "climate.theoverclimatemockname", temps=PRESETS)
    assert vtherm._underlyings[0].is_initialized is False

    await device_reports(hass, STATE_UNAVAILABLE, temperature=13)
    assert of_kind(events, "observed") == []

    # The state that completes the initialization is not an observation
    await device_reports(hass, HVACMode.HEAT, temperature=20)
    assert vtherm._underlyings[0].is_initialized is True
    assert all(observation.kind != UnderlyingObservationKind.AVAILABILITY for observation in of_kind(events, "observed"))

    # Once initialized, a real change is observed by the configured manager only
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
    await hass.async_block_till_done()
    events.clear()

    await device_reports(hass, temperature=21)
    assert len(of_kind(events, "observed")) == 1
    assert unconfigured == []


##
## External commands
##
def count_legacy_hook(vtherm) -> list:
    """Record the calls of the legacy command hook, still run at its historic places"""
    calls = []
    original = vtherm._on_external_command_received

    def legacy_hook():
        calls.append(True)
        original()

    vtherm._on_external_command_received = legacy_hook
    return calls


async def test_external_commands_notify_accepted_user_commands(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """Each accepted public command is notified once, as a user gesture on the thermostat, before it is applied."""
    events = register_plugin(hass, ObserverManager)
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    legacy = count_legacy_hook(vtherm)
    events.clear()

    revision = vtherm.intention_revision
    await vtherm.async_set_temperature(temperature=20.5)
    (info,) = of_kind(events, "command")
    assert info.kind == ExternalCommandKind.TEMPERATURE
    assert info.source == ExternalCommandSource.USER and info.origin is None
    assert info.intention_revision == revision + 1
    assert vtherm.intention_revision > revision
    assert info.monotonic <= time.monotonic()

    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    await vtherm.async_set_preset_mode(VThermPreset.ECO)
    await vtherm.service_set_timed_preset("boost", 10)
    await vtherm.service_cancel_timed_preset()
    await vtherm.set_preset_temperature("eco", 17.5)
    await vtherm.async_set_fan_mode("low")
    await vtherm.async_set_humidity(50)
    assert [info.kind for info in of_kind(events, "command")] == [
        ExternalCommandKind.TEMPERATURE,
        ExternalCommandKind.HVAC_MODE,
        ExternalCommandKind.PRESET,
        ExternalCommandKind.TIMED_PRESET,
        ExternalCommandKind.TIMED_PRESET,
        ExternalCommandKind.PRESET_TEMPERATURE,
        ExternalCommandKind.FAN_MODE,
        ExternalCommandKind.HUMIDITY,
    ]
    assert all(info.source == ExternalCommandSource.USER and info.origin is None for info in of_kind(events, "command"))
    assert len(legacy) == 8


async def test_external_commands_are_notified_before_application(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """The hook sees the requested state the command is about to replace."""
    seen = []

    class SnapshotManager(ObserverManager):
        async def async_on_external_command(self, info: ExternalCommandInfo):
            seen.append((info.kind, self._vtherm.requested_target_temperature, self._vtherm.intention_revision))

    register_plugin(hass, SnapshotManager)
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    seen.clear()
    target, revision = vtherm.requested_target_temperature, vtherm.intention_revision
    await vtherm.async_set_temperature(temperature=21.5)
    assert seen == [(ExternalCommandKind.TEMPERATURE, target, revision)]


async def test_rejected_commands_are_not_notified(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """A locked or invalid command produces neither the notification nor the legacy hook."""
    events = register_plugin(hass, ObserverManager)
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor, switch_entry(**{CONF_LOCK_USERS: True, CONF_LOCK_AUTOMATIONS: True}))
    legacy = count_legacy_hook(vtherm)
    events.clear()

    with pytest.raises(ValueError):
        await vtherm.async_set_preset_mode("unknown_preset")
    with pytest.raises(ServiceValidationError):
        await vtherm.service_set_timed_preset("boost", 0)

    vtherm.lock_manager.change_lock_state(True)
    await vtherm.async_set_temperature(temperature=21)
    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    await vtherm.async_set_preset_mode(VThermPreset.ECO)
    await vtherm.service_set_timed_preset("boost", 10)
    await vtherm.service_cancel_timed_preset()
    assert of_kind(events, "command") == [] and legacy == []


async def test_timed_preset_expiration_is_an_internal_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """The end of a timed preset at its expiration is notified once with the internal source."""
    events = register_plugin(hass, ObserverManager)
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    await vtherm.service_set_timed_preset("boost", 1)
    legacy = count_legacy_hook(vtherm)
    events.clear()

    await vtherm._timed_preset_manager._async_timed_preset_expired(vtherm._timed_preset_manager.timed_preset_end_time)
    (info,) = of_kind(events, "command")
    assert info.kind == ExternalCommandKind.TIMED_PRESET
    assert info.source == ExternalCommandSource.INTERNAL and info.origin is None
    assert vtherm.requested_preset == "comfort" and legacy == []


async def test_recalibration_is_one_internal_command(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """The recalibration is notified once; its own turn off and restoration are not commands."""
    events = register_plugin(hass, ObserverManager)
    vtherm, _, _, _ = await heating_climate_valve_vtherm(hass, fake_temp_sensor)
    legacy = count_legacy_hook(vtherm)
    events.clear()

    with patch("custom_components.versatile_thermostat.thermostat_climate_valve.asyncio.sleep"):
        await vtherm.service_recalibrate_valves(1)
        await hass.async_block_till_done()

    (info,) = of_kind(events, "command")
    assert info.kind == ExternalCommandKind.RECALIBRATION
    assert info.source == ExternalCommandSource.INTERNAL and info.origin is None
    assert len(legacy) == 1
    assert vtherm.requested_hvac_mode == VThermHvacMode_HEAT


async def test_external_demand_manual_semantics_and_stale(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """A demand uses manual preset semantics without rearming legacy tracking."""
    events = register_plugin(hass, ObserverManager)
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    legacy = count_legacy_hook(vtherm)
    revision = vtherm.intention_revision
    events.clear()
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22, expected_revision=revision))
    assert result.status == ExternalDemandStatus.APPLIED
    assert result.adopted_target_temperature == 22 and result.demand_id
    assert vtherm.requested_preset == "none" and legacy == []
    assert of_kind(events, "command")[0].origin == "observer"
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=23, expected_revision=revision))
    assert result.status == ExternalDemandStatus.STALE
    assert vtherm.requested_target_temperature == 22
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.UNCHANGED


@pytest.mark.parametrize("temperature", [float("nan"), float("inf"), True, "22", 0, 100])
async def test_external_demand_rejects_invalid_temperature(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch, temperature):
    """Invalid values leave both the request and a running timed preset untouched."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    await vtherm.service_set_timed_preset("boost", 10)
    before = vtherm.requested_state.to_dict()
    revision = vtherm.intention_revision
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=temperature))
    assert result.status == ExternalDemandStatus.REFUSED
    assert vtherm.requested_state.to_dict() == before and vtherm.intention_revision == revision
    assert vtherm._timed_preset_manager.is_timed_preset_active


async def test_external_demand_reports_commands_and_deferred_resend(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """A mode and setpoint share their demand ID, including the deferred resend."""
    events = register_plugin(hass, ObserverManager)
    vtherm, _ = await heating_climate_vtherm(hass, fake_temp_sensor)
    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    events.clear()
    with patch("custom_components.versatile_thermostat.underlyings.async_call_later") as later:
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", hvac_mode="heat", target_temperature=22))
        assert result.status == ExternalDemandStatus.APPLIED
        callbacks = [call.args[2] for call in later.call_args_list if call.args[2].__name__ == "callback_resend_temp"]
        assert callbacks
        await hass.async_create_task(callbacks[-1](None))
    reports = of_kind(events, "report")
    assert {report.kind for report in reports} == {UnderlyingCommandKind.HVAC_MODE, UnderlyingCommandKind.TARGET_TEMPERATURE}
    assert all(report.origin == "observer" and report.demand_id == result.demand_id for report in reports)
    assert any(report.outcome == UnderlyingCommandOutcome.SENT and report.is_deferred for report in reports), reports
    events.clear()
    await vtherm.async_control_heating(force=True)
    assert of_kind(events, "report") == []


@pytest.mark.parametrize("lock_users,lock_automations", [(True, False), (False, True)])
async def test_plugin_demand_uses_automation_lock_independent_of_context(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch, lock_users, lock_automations):
    """A plugin is an automation even if HA retained the context of a user service."""
    from homeassistant.core import Context
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor, switch_entry(**{CONF_LOCK_USERS: lock_users, CONF_LOCK_AUTOMATIONS: lock_automations}))
    vtherm.lock_manager.change_lock_state(True)
    for context in (Context(user_id="test-user"), None):
        vtherm._context = context
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
        assert (result.status == ExternalDemandStatus.REFUSED) == lock_automations


async def test_internal_fan_request_is_not_a_user_gesture(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """A plugin fan adjustment is internal while the climate setter is a user command."""
    events = register_plugin(hass, ObserverManager)
    vtherm, _ = await heating_climate_vtherm(hass, fake_temp_sensor)
    events.clear()
    await vtherm.async_set_underlying_fan_mode("low")
    internal = of_kind(events, "command")
    assert internal, "the fan request must be notified"
    assert all(info.source == ExternalCommandSource.INTERNAL for info in internal)
    events.clear()
    await vtherm.async_set_fan_mode("high")
    assert of_kind(events, "command")[0].source == ExternalCommandSource.USER


async def test_failure_after_state_calculation_restores_effective_state(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """A failure inside update_states cannot leave the rejected target effective."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    requested = vtherm.requested_state.to_dict()
    current = vtherm.current_state.to_dict()
    with patch.object(vtherm, "recalculate", side_effect=RuntimeError("recalculation failed")):
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.REFUSED
    assert vtherm.requested_state.to_dict() == requested
    assert vtherm.current_state.to_dict() == current


async def test_failed_demand_does_not_restore_over_a_newer_intention(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """A later request received during application wins even when the older update fails."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    async def update_with_new_intention(*args, **kwargs):
        vtherm.requested_state.set_target_temperature(25)
        raise RuntimeError("older update failed")
    with patch.object(vtherm, "update_states", side_effect=update_with_new_intention):
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.REFUSED
    assert vtherm.requested_target_temperature == 25


async def test_already_present_setpoint_updates_reference(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """A known device value becomes the deduplication reference without sending it back."""
    from custom_components.versatile_thermostat.operation_context import OperationContext, operation_scope
    events = register_plugin(hass, ObserverManager)
    vtherm, _ = await heating_climate_vtherm(hass, fake_temp_sensor)
    await device_reports(hass, temperature=23)
    under = vtherm.underlying_entities[0]
    under.mark_temperature_as_sent(21)
    events.clear()
    with operation_scope(vtherm, OperationContext("observer", "test-demand")):
        sent = await under.set_temperature(23, vtherm.max_temp, vtherm.min_temp)
    assert sent is False
    assert under.last_sent_temperature == 23
    assert any(report.outcome == UnderlyingCommandOutcome.ALREADY_IN_PLACE for report in of_kind(events, "report"))


async def test_external_demand_admission_and_off(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """Readiness, supported modes and lock apply; a target-only demand never starts heating."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor, switch_entry(**{CONF_LOCK_USERS: True, CONF_LOCK_AUTOMATIONS: True}))
    await vtherm.async_set_hvac_mode(VThermHvacMode_OFF)
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.APPLIED
    assert vtherm.vtherm_hvac_mode == VThermHvacMode_OFF
    with patch.object(type(vtherm), "is_ready", new_callable=PropertyMock, return_value=False):
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=23))
        assert result.status == ExternalDemandStatus.NOT_READY
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", hvac_mode="unsupported"))
    assert result.status == ExternalDemandStatus.REFUSED
    vtherm.lock_manager.change_lock_state(True)
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=23))
    assert result.status == ExternalDemandStatus.REFUSED and result.reason == "locked"
    assert vtherm.requested_target_temperature == 22


async def test_external_demand_preserves_manual_override_resume(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """A manual demand can interrupt and later resume a regular timed preset."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor, switch_entry(**{CONF_MANUAL_OVERRIDE_DURATION_MIN: 5}))
    await vtherm.service_set_timed_preset("boost", 10)
    manager = vtherm.timed_preset_manager
    end = manager.timed_preset_end_time
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.APPLIED
    assert manager.is_manual_override and vtherm.requested_preset == "none"
    await manager._async_timed_preset_expired(manager.timed_preset_end_time)
    assert manager.timed_preset == VThermPreset.BOOST
    assert manager.timed_preset_end_time == end


async def test_external_demand_failure_restores_requested_and_timed_state(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """An application failure restores the old demand and original timed expiration."""
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    await vtherm.service_set_timed_preset("boost", 10)
    before = vtherm.requested_state.to_dict()
    preset = vtherm.timed_preset_manager.capture_runtime_state()
    with patch.object(vtherm, "update_states", AsyncMock(side_effect=RuntimeError("application failed"))):
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", hvac_mode="off", target_temperature=22))
    assert result.status == ExternalDemandStatus.REFUSED
    assert vtherm.requested_state.to_dict() == before
    assert vtherm.timed_preset_manager.capture_runtime_state() == preset


async def test_external_demand_rechecks_revision_after_hook(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """A newer intention created by a hook wins over the suspended demand."""
    class ReentrantManager(ObserverManager):
        async def async_on_external_command(self, info):
            if info.origin is not None:
                self._vtherm.requested_state.set_target_temperature(25)

    register_plugin(hass, ReentrantManager)
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.STALE
    assert vtherm.requested_target_temperature == 25


async def test_external_demand_refused_during_recalibration(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """An exclusive valve operation rejects adoption without changing the request."""
    events = register_plugin(hass, ObserverManager)
    vtherm, _, _, _ = await heating_climate_valve_vtherm(hass, fake_temp_sensor)
    events.clear()
    before = vtherm.requested_state.to_dict()
    async with vtherm._recalibrate_lock:
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.REFUSED and result.reason == "busy"
    assert vtherm.requested_state.to_dict() == before
    assert of_kind(events, "command") == []


async def test_induced_service_failure_is_reported(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """Service failure is distinct from a successful send and preserves the adopted intention."""
    events = register_plugin(hass, ObserverManager)
    vtherm, _ = await heating_climate_vtherm(hass, fake_temp_sensor)
    events.clear()
    with patch.object(type(hass.services), "async_call", AsyncMock(side_effect=RuntimeError("service failed"))):
        result = await vtherm.async_request_external_demand(ExternalDemand("observer", target_temperature=22))
    assert result.status == ExternalDemandStatus.APPLIED
    assert any(report.outcome == UnderlyingCommandOutcome.FAILED for report in of_kind(events, "report"))


@pytest.mark.parametrize("temperature", [float("nan"), "not-a-temperature"])
async def test_invalid_delivered_value_is_still_observed(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, temperature):
    """An unusable raw value is observed with a filtered target context."""
    events = register_plugin(hass, ObserverManager)
    await heating_climate_vtherm(hass, fake_temp_sensor)
    events.clear()
    await device_reports(hass, temperature=temperature)
    (observation,) = of_kind(events, "observed")
    assert observation.kind == UnderlyingObservationKind.TARGET_TEMPERATURE
    assert observation.observed_target_temperature is None
    assert observation.new_value is not None
    assert str(observation.new_value) == str(temperature)


async def test_removal_observation_survives_normal_handler_failure(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor):
    """A failure in normal handling cannot prevent invalidating a plugin's removed device."""
    events = register_plugin(hass, ObserverManager)
    vtherm, _ = await heating_climate_vtherm(hass, fake_temp_sensor)
    under = vtherm.underlying_entities[0]
    old_state = hass.states.get(CLIMATE)
    events.clear()
    with patch.object(under, "_handle_climate_change", AsyncMock(side_effect=RuntimeError("normal handler failed"))):
        with pytest.raises(RuntimeError, match="normal handler failed"):
            await under._underlying_changed(CLIMATE, None, old_state)
    assert of_kind(events, "observed")[0].kind == UnderlyingObservationKind.REMOVED


async def test_expiration_notification_cannot_extend_a_bounded_hold(hass: HomeAssistant, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_switch):
    """Reacquiring a token in the expiration notification does not postpone that expiration."""
    class HoldingManager(ObserverManager):
        async def async_on_external_command(self, info):
            if info.kind == ExternalCommandKind.TIMED_PRESET and info.source == ExternalCommandSource.INTERNAL:
                await self._vtherm.async_hold_preset_expiration("observer", 30)

    register_plugin(hass, HoldingManager)
    vtherm = await heating_switch_vtherm(hass, fake_temp_sensor)
    await vtherm.service_set_timed_preset("boost", 10)
    manager = vtherm.timed_preset_manager
    await manager._async_timed_preset_expired(manager.timed_preset_end_time)
    assert not manager.is_timed_preset_active
    assert manager._expiration_holds == {}
