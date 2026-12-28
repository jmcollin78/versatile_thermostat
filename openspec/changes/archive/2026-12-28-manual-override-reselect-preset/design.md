# Design

## Context

A manual override keeps the desired preset in `requested_state`. When the user selects a preset, `BaseThermostat.async_set_preset_mode` calls `FeatureTimedPresetManager.cancel_manual_override_without_revert`, sets the selected preset and updates the state. If the selected preset equals the desired preset, `requested_state` is not marked as changed, so the thermostat keeps the manual temperature.

## Goals / Non-Goals

**Goals:**
- Apply the selected preset whenever it cancels a manual override.

**Non-Goals:**
- Changing how manual overrides start or expire.
- Changing regular timed presets.

## Decisions

Call `requested_state.force_changed()` in `cancel_manual_override_without_revert` after resetting the override. The following `update_states(force=True)` then recalculates the state with the selected preset. `_end_timed_preset` already uses the same call when a timer ends or is cancelled.

The method returns early when no manual override is active, so selecting the current preset outside an override is unchanged.

**Alternative: change `async_set_preset_mode`.** Rejected because it would put timed preset logic in `base_thermostat.py`.

This is a fix inside the existing core manager. It needs no plugin API change and no migration.

## Risks / Trade-offs

- Cancelling a manual override by selecting a preset always recalculates the state. This is the intended result of the selection.
