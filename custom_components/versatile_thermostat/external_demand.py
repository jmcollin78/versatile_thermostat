"""External commands notification and external demand application.

The external command hook tells the plugins that the thermostat accepted a
command, before it is applied. The external demand lets a plugin change the
requested state with the semantics of a manual gesture.
"""

from __future__ import annotations

from copy import copy
import time
import uuid
from typing import TYPE_CHECKING

from vtherm_api import (
    ExternalCommandInfo,
    ExternalCommandKind,
    ExternalCommandSource,
    ExternalDemand,
    ExternalDemandResult,
    ExternalDemandStatus,
)
from vtherm_api.log_collector import get_vtherm_logger

from .commons import is_finite_number
from .operation_context import OperationContext, operation_scope
from .vtherm_hvac_mode import VThermHvacMode
from .vtherm_preset import VThermPreset

if TYPE_CHECKING:
    from .base_thermostat import BaseThermostat

_LOGGER = get_vtherm_logger(__name__)

# Cause of the end event of a timed preset dropped by a demand
TIMED_PRESET_END_CAUSE = "external_demand"

# Kinds of command that change the requested state, hence the intention revision
_INTENTION_KINDS = frozenset(
    {
        ExternalCommandKind.HVAC_MODE,
        ExternalCommandKind.TEMPERATURE,
        ExternalCommandKind.PRESET,
        ExternalCommandKind.TIMED_PRESET,
        ExternalCommandKind.RECALIBRATION,
    }
)


async def async_notify_external_command(
    vtherm: "BaseThermostat",
    kind: ExternalCommandKind,
    source: ExternalCommandSource = ExternalCommandSource.USER,
    origin: str | None = None,
) -> None:
    """Notify the external managers of an accepted command, before it is applied."""
    revision = vtherm.intention_revision
    info = ExternalCommandInfo(
        kind=kind,
        source=source,
        origin=origin,
        intention_revision=revision + 1 if kind in _INTENTION_KINDS else revision,
        monotonic=time.monotonic(),
    )
    await vtherm.external_manager.async_on_external_command(info)


def _refusal(vtherm: BaseThermostat, demand: ExternalDemand) -> tuple[ExternalDemandStatus, str] | None:
    if not vtherm.is_ready or vtherm.is_removed:
        return ExternalDemandStatus.NOT_READY, "not_ready"
    if not vtherm.accepts_external_demands:
        return ExternalDemandStatus.REFUSED, "busy"
    if not isinstance(demand, ExternalDemand) or not isinstance(demand.origin, str) or not demand.origin.strip():
        return ExternalDemandStatus.REFUSED, "invalid_origin"
    if demand.expected_revision is not None and demand.expected_revision != vtherm.intention_revision:
        return ExternalDemandStatus.STALE, "intention_changed"
    if demand.hvac_mode is None and demand.target_temperature is None:
        return ExternalDemandStatus.REFUSED, "empty_demand"
    if demand.hvac_mode is not None and demand.hvac_mode not in [str(mode) for mode in vtherm.vtherm_hvac_modes]:
        return ExternalDemandStatus.REFUSED, "unsupported_hvac_mode"
    if demand.target_temperature is not None:
        target = demand.target_temperature
        if not is_finite_number(target) or (vtherm.min_temp is not None and target < vtherm.min_temp) or (vtherm.max_temp is not None and target > vtherm.max_temp):
            return ExternalDemandStatus.REFUSED, "invalid_temperature"
    method = "async_set_temperature" if demand.target_temperature is not None else "async_set_hvac_mode"
    if vtherm.lock_manager.check_is_locked(method, source_is_user=False):
        return ExternalDemandStatus.REFUSED, "locked"
    return None


def _result(vtherm: BaseThermostat, status: ExternalDemandStatus, reason: str, demand_id: str | None = None) -> ExternalDemandResult:
    return ExternalDemandResult(
        status=status,
        reason=reason,
        adopted_hvac_mode=str(vtherm.requested_hvac_mode),
        adopted_target_temperature=vtherm.requested_target_temperature,
        intention_revision=vtherm.intention_revision,
        demand_id=demand_id,
    )


async def async_apply_external_demand(vtherm: BaseThermostat, demand: ExternalDemand) -> ExternalDemandResult:
    """Apply a validated plugin demand through the normal state and preset engines."""
    if refusal := _refusal(vtherm, demand):
        return _result(vtherm, *refusal)

    revision = vtherm.intention_revision
    kind = ExternalCommandKind.TEMPERATURE if demand.target_temperature is not None else ExternalCommandKind.HVAC_MODE
    await async_notify_external_command(vtherm, kind, origin=demand.origin)
    if refusal := _refusal(vtherm, demand):
        return _result(vtherm, *refusal)
    if revision != vtherm.intention_revision:
        return _result(vtherm, ExternalDemandStatus.STALE, "intention_changed")

    requested = vtherm.requested_state
    previous = copy(requested)
    previous_current = copy(vtherm.current_state)
    timed = vtherm._timed_preset_manager
    preset_snapshot = timed.capture_runtime_state()
    echo_references = []
    demand_id = uuid.uuid4().hex
    context = OperationContext(demand.origin, demand_id)
    applied_revision = revision
    try:
        with operation_scope(vtherm, context):
            if demand.echo_of_device_state and demand.target_temperature is not None and vtherm.is_over_climate:
                for under in vtherm.underlying_entities:
                    if under.underlying_target_temperature == demand.target_temperature:
                        echo_references.append((under, under.last_sent_temperature))
                        under.mark_temperature_as_sent(demand.target_temperature)
            if demand.hvac_mode is not None:
                requested.set_hvac_mode(VThermHvacMode(demand.hvac_mode))
            if demand.target_temperature is not None:
                requested.set_target_temperature(demand.target_temperature)
                if demand.as_manual_gesture:
                    if timed.can_start_manual_override(previous.preset):
                        requested.set_preset(VThermPreset.NONE)
                        applied_revision = requested.revision
                        await timed.start_manual_override(previous.preset, command_cause=demand.origin)
                        status = ExternalDemandStatus.APPLIED if requested != previous else ExternalDemandStatus.UNCHANGED
                        return _result(vtherm, status, status.value, demand_id)
                    timed.cancel_without_revert(cause=TIMED_PRESET_END_CAUSE)
                    requested.set_preset(VThermPreset.NONE)
            applied_revision = requested.revision
            await vtherm.update_states(force=True, _command_cause=demand.origin)
    except Exception:
        _LOGGER.exception("%s - Could not apply external demand from %s", vtherm, demand.origin)
        if requested.revision == applied_revision:
            requested.set_hvac_mode(previous.hvac_mode)
            requested.set_target_temperature(previous.target_temperature)
            requested.set_preset(previous.preset)
            timed.restore_runtime_state(preset_snapshot)
            vtherm.current_state.set_hvac_mode(previous_current.hvac_mode)
            vtherm.current_state.set_target_temperature(previous_current.target_temperature)
            vtherm.current_state.set_preset(previous_current.preset)
            vtherm.current_state.reset_changed()
            for under, last_sent in echo_references:
                under.mark_temperature_as_sent(last_sent)
            requested.force_changed()
            try:
                await vtherm.update_states(force=True)
            except Exception:
                _LOGGER.exception("%s - Could not publish state after external demand rollback", vtherm)
        return _result(vtherm, ExternalDemandStatus.REFUSED, "application_failed", demand_id)
    status = ExternalDemandStatus.APPLIED if requested != previous else ExternalDemandStatus.UNCHANGED
    return _result(vtherm, status, status.value, demand_id)
