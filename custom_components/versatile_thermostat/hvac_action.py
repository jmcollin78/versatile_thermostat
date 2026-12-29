"""Normalize and aggregate underlying climate HVAC actions."""

from homeassistant.components.climate import HVACAction


def normalize_hvac_action(action: HVACAction | str | None) -> HVACAction | None:
    """Normalize Home Assistant HVAC actions while rejecting unknown values."""
    try:
        normalized_action = HVACAction(action)
    except (TypeError, ValueError):
        return None
    if normalized_action == HVACAction.PREHEATING:
        return HVACAction.HEATING
    return normalized_action


def is_active_hvac_action(action: HVACAction | str | None) -> bool:
    """Return whether a normalized action represents observed activity."""
    normalized_action = normalize_hvac_action(action)
    return normalized_action not in (None, HVACAction.IDLE, HVACAction.OFF)


def aggregate_hvac_actions(
    actions: list[HVACAction | str | None],
) -> HVACAction | None:
    """Aggregate known actions, returning unknown for conflicting priorities."""
    known_actions = {normalized_action for action in actions if (normalized_action := normalize_hvac_action(action)) is not None}

    if HVACAction.HEATING in known_actions and HVACAction.COOLING in known_actions:
        return None
    if HVACAction.HEATING in known_actions:
        return HVACAction.HEATING
    if HVACAction.COOLING in known_actions:
        return HVACAction.COOLING

    nonthermal_actions = known_actions.difference(
        {
            HVACAction.HEATING,
            HVACAction.COOLING,
            HVACAction.IDLE,
            HVACAction.OFF,
        }
    )
    if len(nonthermal_actions) > 1:
        return None
    if nonthermal_actions:
        return next(iter(nonthermal_actions))
    if HVACAction.IDLE in known_actions:
        return HVACAction.IDLE
    if HVACAction.OFF in known_actions:
        return HVACAction.OFF
    return None
