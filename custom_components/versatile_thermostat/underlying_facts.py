"""Public copies of the facts an over_climate thermostat holds about its underlying climates.

Plugins receive these immutable values; they never get the underlying objects of the core.
"""

from __future__ import annotations

import math
import time
from typing import TYPE_CHECKING, Any

from homeassistant.const import ATTR_TEMPERATURE, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import State
from homeassistant.components.climate import ATTR_FAN_MODE, ATTR_HVAC_ACTION
from vtherm_api import UnderlyingDiagnosticState, UnderlyingObservation, UnderlyingObservationKind

if TYPE_CHECKING:
    from .thermostat_climate import ThermostatOverClimate
    from .underlyings import UnderlyingClimate

# HVAC modes a climate entity can deliver, the other states are not a mode
_DELIVERED_HVAC_MODES = frozenset({"off", "heat", "cool", "auto", "dry", "fan_only", "heat_cool", "sleep"})

_ATTRIBUTE_KINDS = (
    (UnderlyingObservationKind.TARGET_TEMPERATURE, ATTR_TEMPERATURE),
    (UnderlyingObservationKind.HVAC_ACTION, ATTR_HVAC_ACTION),
    (UnderlyingObservationKind.FAN_MODE, ATTR_FAN_MODE),
)


def _is_available(state: State | None) -> bool:
    return state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)


def _attribute(state: State | None, name: str) -> Any:
    return state.attributes.get(name) if state is not None and state.attributes else None


def _hvac_mode(state: State | None) -> str | None:
    return state.state if _is_available(state) and state.state in _DELIVERED_HVAC_MODES else None


def _usable_target_temperature(value: Any, vtherm: ThermostatOverClimate) -> float | None:
    """The delivered setpoint, or None when it is not a finite number inside min_temp..max_temp."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    if vtherm.min_temp is not None and vtherm.max_temp is not None and not vtherm.min_temp <= value <= vtherm.max_temp:
        return None
    return float(value)


def _temperature_step(under: UnderlyingClimate, vtherm: ThermostatOverClimate) -> float | None:
    step = under.target_temperature_step
    return step if step is not None else vtherm.target_temperature_step


def build_underlying_diagnostic(under: UnderlyingClimate, vtherm: ThermostatOverClimate) -> UnderlyingDiagnosticState:
    """Copy the current facts about one underlying climate."""
    state = under.state_manager.get_state(under.entity_id)
    available = _is_available(state)
    return UnderlyingDiagnosticState(
        entity_id=under.entity_id,
        commanded_hvac_mode=None if under.commanded_hvac_mode is None else str(under.commanded_hvac_mode),
        observed_hvac_mode=_hvac_mode(state),
        observed_target_temperature=_usable_target_temperature(_attribute(state, ATTR_TEMPERATURE), vtherm) if available else None,
        last_sent_temperature=under.last_sent_temperature,
        last_off_sent_at=under.last_off_sent_at,
        target_temperature_step=_temperature_step(under, vtherm),
        min_temp=vtherm.min_temp,
        max_temp=vtherm.max_temp,
        is_initialized=under.is_initialized,
        is_available=available,
    )


def build_underlying_observations(
    under: UnderlyingClimate,
    vtherm: ThermostatOverClimate,
    old_state: State | None,
    new_state: State | None,
) -> list[UnderlyingObservation]:
    """One observation per attribute delivered differently between two states of an underlying climate."""
    changes: list[tuple[UnderlyingObservationKind, Any, Any]] = []
    if new_state is None:
        changes.append((UnderlyingObservationKind.REMOVED, None if old_state is None else old_state.state, None))
    elif _is_available(old_state) != _is_available(new_state):
        changes.append((UnderlyingObservationKind.AVAILABILITY, None if old_state is None else old_state.state, new_state.state))
    elif _is_available(new_state):
        if old_state is not None and old_state.state != new_state.state:
            changes.append((UnderlyingObservationKind.HVAC_MODE, old_state.state, new_state.state))
        for kind, attribute in _ATTRIBUTE_KINDS:
            old_value, new_value = _attribute(old_state, attribute), _attribute(new_state, attribute)
            if old_value != new_value:
                changes.append((kind, old_value, new_value))

    if not changes:
        return []

    available = _is_available(new_state)
    observed_hvac_mode = _hvac_mode(new_state)
    observed_target_temperature = _usable_target_temperature(_attribute(new_state, ATTR_TEMPERATURE), vtherm) if available else None
    step = _temperature_step(under, vtherm)
    is_initialized = all(other.is_initialized for other in vtherm.underlying_entities)
    revision = vtherm.intention_revision
    monotonic = time.monotonic()
    return [
        UnderlyingObservation(
            climate_entity_id=under.entity_id,
            kind=kind,
            old_value=old_value,
            new_value=new_value,
            observed_hvac_mode=observed_hvac_mode,
            observed_target_temperature=observed_target_temperature,
            target_temperature_step=step,
            min_temp=vtherm.min_temp,
            max_temp=vtherm.max_temp,
            last_sent_temperature=under.last_sent_temperature,
            last_off_sent_at=under.last_off_sent_at,
            is_initialized=is_initialized,
            intention_revision=revision,
            monotonic=monotonic,
        )
        for kind, old_value, new_value in changes
    ]
