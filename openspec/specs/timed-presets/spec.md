# Timed Presets

## Purpose

Defines temporary timed preset overrides, timed manual temperature overrides, expiry restoration, resumption of interrupted timed presets, state persistence, and expiration holds.

## Requirements

### Requirement: Timed preset application and cancellation
The `set_timed_preset` service SHALL validate that `preset` is supported and `duration_minutes` is strictly positive, remember the original preset when starting from an inactive state, apply the timed preset until expiry, emit `versatile_thermostat_timed_preset_event` on start and end, and restore the original preset upon expiry or via `cancel_timed_preset`.

#### Scenario: Timed boost preset expires and restores previous preset
- **GIVEN** a thermostat in `eco` preset
- **WHEN** `set_timed_preset` is called with `preset: "boost"` and `duration_minutes: 30`
- **THEN** the thermostat switches to `boost`, emits a `start` timed-preset event, and after 30 minutes restores `eco` and emits an `end` event with `cause: "expired"`

#### Scenario: Cancelling a timed preset restores original preset immediately
- **GIVEN** a thermostat running a timed `boost` preset originally from `comfort`
- **WHEN** `cancel_timed_preset` is called before expiry
- **THEN** the timer is cancelled, `comfort` is restored immediately, and an `end` event with `cause: "cancelled"` is emitted

#### Scenario: Invalid timed preset or non-positive duration rejected
- **WHEN** `set_timed_preset` is called with an unsupported preset name or `duration_minutes <= 0`
- **THEN** the service raises a validation error

### Requirement: Manual override duration and resumption of interrupted timed presets
When `manual_override_duration_min` is positive and a manual temperature change occurs while a non-`none` preset or timed preset is active, the thermostat SHALL start a manual override (`none` preset) for `manual_override_duration_min` minutes, extend the timer on subsequent manual changes, resume an interrupted regular timed preset if still unexpired upon expiry, and cancel without reverting if the user selects a preset.

#### Scenario: Manual temperature change interrupts and later resumes a timed preset
- **GIVEN** a thermostat with `manual_override_duration_min=15` currently in a 60-minute timed `boost` preset (45 minutes remaining)
- **WHEN** the user sets a manual target temperature and 15 minutes pass
- **THEN** the thermostat applies the manual temperature for 15 minutes and then resumes the timed `boost` preset for its remaining 30 minutes

#### Scenario: Selecting a preset cancels manual override without reverting
- **GIVEN** a thermostat in an active manual override originally from `comfort`
- **WHEN** the user selects the `eco` preset
- **THEN** the manual override ends with `cause: "preset_selected"` and the thermostat stays in `eco`

### Requirement: Persistence and restoration of timed presets
The thermostat SHALL persist active timed preset and manual override metadata across restarts, re-arming unexpired timers on startup and immediately restoring the original preset if expiry occurred while offline.

#### Scenario: Timed preset expired during Home Assistant restart
- **GIVEN** a thermostat that had an active timed `boost` preset originally from `comfort` whose end time passed while Home Assistant was stopped
- **WHEN** the thermostat restarts and completes initialization
- **THEN** the expired timed preset is cleared and `comfort` is restored

### Requirement: Bounded preset expiration holds
The thermostat SHALL allow external plugins to acquire independent opaque expiration hold tokens capped at 30 seconds without altering the original expiration timestamp, releasing all generic holds automatically on real requested-state intention changes or unload, and reconciling any overdue expiry when the final hold releases.

#### Scenario: Releasing final hold after expiration triggers immediate expiry
- **GIVEN** a timed preset whose expiration time passes while an external plugin holds a valid expiration hold token
- **WHEN** the plugin releases that hold token
- **THEN** the overdue timed preset expires immediately and restores the original preset

#### Scenario: Intention change automatically releases generic holds
- **GIVEN** a timed preset with an active generic expiration hold
- **WHEN** the requested state changes preset, HVAC mode, or target temperature
- **THEN** all generic expiration holds are released automatically
