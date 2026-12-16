# Thermostat Lifecycle

## Purpose

Manages integration setup, thermostat type instantiation, startup readiness, state restoration across restarts, companion entity creation, bus events, and entry reloading for Versatile Thermostat.

## Requirements

### Requirement: Thermostat type instantiation
The integration SHALL instantiate a climate entity matching the configured thermostat type (`over_switch`, `over_valve`, `over_climate`, or `over_climate` with direct valve regulation) for each non-central config entry, and SHALL NOT create a climate entity for a central configuration entry.

#### Scenario: Central configuration entry setup
- **WHEN** a config entry of type `thermostat_central_config` is set up
- **THEN** no climate entity is created
- **AND** central power and optional central boiler managers are initialized

#### Scenario: Over-climate with valve regulation setup
- **WHEN** a config entry of type `thermostat_over_climate` has `auto_regulation_mode` set to valve regulation
- **THEN** a climate entity with direct valve regulation capabilities is created instead of a standard setpoint-only climate thermostat

#### Scenario: Unknown thermostat type
- **WHEN** a config entry specifies an unrecognized thermostat type
- **THEN** the integration logs an error and creates no climate entity

### Requirement: Startup readiness gating
A thermostat SHALL defer state resolution and heating or cooling control until integration startup completes and every underlying entity has reported an initial state.

#### Scenario: Control loop called before underlyings are ready
- **WHEN** a sensor event or periodic cycle triggers control before all underlying entities have initialized
- **THEN** the thermostat skips state updates and underlying commands until readiness is reached

#### Scenario: Last underlying entity initializes
- **WHEN** the final underlying entity reports its initial state after startup completes
- **THEN** the thermostat becomes ready, refreshes all feature managers, recalculates effective state, and executes initial control

### Requirement: State restoration on startup
On startup, a thermostat SHALL restore its previous requested state, effective state, off/mode reasons, cumulative energy, inhibition state, and feature manager states from Home Assistant restored state.

#### Scenario: Restoration with saved state
- **WHEN** a thermostat starts and Home Assistant provides a previous saved state
- **THEN** the thermostat restores its requested and effective HVAC mode, target temperature, preset, cumulative energy (converting legacy units into Wh), inhibition gate, and feature manager state

#### Scenario: First startup without saved state
- **WHEN** a thermostat starts with no previous saved state
- **THEN** the target temperature defaults to the configured maximum temperature in AC mode or the configured minimum temperature otherwise, and cumulative energy starts at zero

### Requirement: Companion entities per thermostat type
The integration SHALL expose diagnostic sensors, binary sensors, configuration numbers, and central controls matching the entry type and enabled features.

#### Scenario: Diagnostic sensors for a proportional thermostat
- **WHEN** an `over_switch`, `over_valve`, or `over_climate` valve-regulation entry with a proportional algorithm is set up
- **THEN** room slope, EMA temperature, on-percent, on-time, and off-time sensors are created, and last-temperature timestamp sensors are created disabled by default
- **AND** energy and mean power sensors are created when `device_power` is configured

#### Scenario: Preset temperature number entities
- **WHEN** a non-central thermostat does not inherit presets from central configuration
- **THEN** preset temperature number entities are created for its configured heating presets, extended with AC presets when AC mode is enabled and with away presets when presence detection is enabled

#### Scenario: Central configuration entities
- **WHEN** a central configuration entry is set up
- **THEN** a central mode select entity and central preset temperature numbers (including AC and away presets) are created
- **AND** boiler threshold numbers, boiler demand sensors, and a central boiler binary sensor are created if central boiler control is enabled

### Requirement: Entry reload and unload
The integration SHALL support reloading all entries via the `versatile_thermostat.reload` service, reloading all entries when central configuration changes, and unloading entries cleanly while preserving registered plugins.

#### Scenario: Central configuration entry updated
- **WHEN** the central configuration entry is updated through the options flow
- **THEN** the integration pauses central boiler evaluation, reloads all Versatile Thermostat entries, refreshes boiler links, and resumes boiler evaluation

#### Scenario: Non-central entry updated
- **WHEN** a single thermostat config entry is updated through the options flow
- **THEN** only that entry is reloaded and re-linked without reloading unrelated thermostats

#### Scenario: Unloading last entry while plugins remain registered
- **WHEN** the last Versatile Thermostat config entry is unloaded while external plugin algorithms or feature managers remain registered
- **THEN** the integration unloads all platforms and keeps the shared plugin registry active

#### Scenario: Reloading the last entry without plugins
- **GIVEN** an instance whose only config entry is a thermostat, with no central configuration and no plugin registration
- **WHEN** that entry is reloaded
- **THEN** the shared log collector is restored for the reloaded entry, so the log download service and the log LLM tool keep operating without a Home Assistant restart

### Requirement: Event bus notifications
When significant thermostat transitions occur, the integration SHALL fire typed events on the Home Assistant event bus containing the entity ID, thermostat name, and current state attributes.

#### Scenario: Effective HVAC mode or preset changes
- **WHEN** a thermostat's effective HVAC mode or effective preset changes during state calculation
- **THEN** the integration fires `versatile_thermostat_hvac_mode_event` or `versatile_thermostat_preset_event` with the updated value and thermostat metadata
