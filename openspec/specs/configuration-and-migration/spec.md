# Configuration and Migration

## Purpose

Covers menu-driven config and options flows, input validation, central configuration inheritance, global YAML settings, and automatic config entry schema migrations.

## Requirements

### Requirement: Menu-driven config and options flows
The integration SHALL provide a menu-driven flow for creating and updating entries where the thermostat type is chosen only at creation, feature steps appear dynamically according to enabled features, and finalization is blocked until all mandatory parameters for the chosen type are present.

#### Scenario: Single central configuration enforced
- **GIVEN** an enabled central configuration entry already exists
- **WHEN** a user starts creating a new Versatile Thermostat config entry
- **THEN** the `thermostat_central_config` option is omitted from the thermostat type selector

#### Scenario: Incomplete configuration cannot be finalized
- **GIVEN** a new `over_switch` entry whose underlying switch entities have not been configured
- **WHEN** the user views the configuration menu
- **THEN** the menu displays the incomplete-configuration item instead of finalize and prevents saving

#### Scenario: Disabling a feature cleans stale keys on finalize
- **GIVEN** a thermostat previously configured with window detection where the user disables the window feature
- **WHEN** the user finalizes the options flow
- **THEN** window sensor, threshold, start-blocking setting, and central-config inheritance keys for that feature are removed from saved entry data

### Requirement: Configuration input validation
The config and options flows SHALL validate entity existence, mutually exclusive window detection methods, central configuration availability, boiler service templates, valve entity cardinality and opening bounds, virtual switch command syntax, and 4-digit lock codes.

#### Scenario: Both window sensor and auto-detection thresholds configured
- **WHEN** a user submits both a window sensor entity ID and automatic window detection thresholds
- **THEN** the form rejects the submission with error `window_open_detection_method`

#### Scenario: Invalid valve opening bounds or cardinality
- **WHEN** a user submits `max_opening_degrees` less than or equal to `min_opening_degrees`, exceeding the valve entity maximum, or with more values than configured valves
- **THEN** the form rejects the submission with the corresponding valve validation error

#### Scenario: Non-switch underlying without virtual switch commands
- **GIVEN** an `over_switch` thermostat targeting an underlying entity outside `switch` and `input_boolean` domains
- **WHEN** the user submits the type step without matching on/off virtual switch commands in `command/arg:value` syntax
- **THEN** the form rejects the submission with error `vswitch_configuration_incorrect`

#### Scenario: Invalid lock code format
- **WHEN** a user submits a lock code that is not exactly four decimal digits
- **THEN** the form rejects the submission with error `lock_code_incorrect`

### Requirement: Central configuration inheritance
When a thermostat enables central configuration inheritance for a parameter group, runtime configuration SHALL inherit that group's values from the central configuration entry while retaining explicitly local settings such as the per-thermostat power display unit.

#### Scenario: Inherited group ignores stale local values
- **GIVEN** a thermostat with `use_tpi_central_config` enabled and a central configuration defining TPI coefficients
- **WHEN** the thermostat initializes its merged configuration
- **THEN** the central TPI coefficients are used even if old local TPI values existed in the entry

#### Scenario: Per-thermostat power unit remains local
- **GIVEN** a thermostat with `use_power_central_config` enabled and its own `power_unit` set to `w` while central configuration uses `auto`
- **WHEN** the thermostat initializes its merged configuration
- **THEN** the thermostat inherits central power sensors while preserving its local `w` power unit

#### Scenario: Central inheritance rejected without central entry
- **GIVEN** no central configuration entry exists
- **WHEN** a user enables a central inheritance flag or central boiler participation
- **THEN** the form rejects the submission with error `no_central_config`

#### Scenario: Window start blocking follows the chosen configuration
- **GIVEN** central Window settings enable discarding starts during window turn-off
- **WHEN** a thermostat inherits those settings
- **THEN** it uses the central value even if its entry contains a stale local value
- **AND** a thermostat using local Window settings retains its local choice

### Requirement: Global YAML configuration
The integration SHALL accept global optional parameters under `versatile_thermostat:` in `configuration.yaml` for expert self-regulation (`auto_regulation_expert`), safety outdoor sensor check (`safety_mode`), global power cap (`max_on_percent`), short EMA smoothing (`short_ema_params`), log buffer retention (`log_buffer_max_age_hours`, default 4 hours), and Assist LLM exposure (`llm_mode`, default `all`).

#### Scenario: Expert self-regulation YAML omitted
- **GIVEN** a climate thermostat configured with `Expert` self-regulation mode and no `auto_regulation_expert` block in `configuration.yaml`
- **WHEN** the thermostat initializes
- **THEN** the integration logs an error and falls back to zeroed no-op PI regulation parameters

#### Scenario: Global safety outdoor check disabled
- **GIVEN** `safety_mode.check_outdoor_sensor` is set to `false` in `configuration.yaml`
- **WHEN** safety evaluation runs on any thermostat
- **THEN** stale outdoor temperature measurements do not trigger safety mode

### Requirement: Config entry schema migration
The integration SHALL cumulatively migrate config entries from earlier schema versions up to version 2.6, normalizing legacy entity lists, renamed safety keys, temperature sync keys, power units, and removing obsolete keys and orphaned core entities from extracted features.

#### Scenario: Migrating legacy v2.0 entry to v2.6
- **WHEN** a config entry at version 2.0 with `heater_entity1_id` and `security_delay_min` is loaded
- **THEN** the integration migrates it to version 2.6 with `underlying_entity_ids`, `safety_delay_min`, inferred `power_unit`, and removes obsolete keys

#### Scenario: Cleaning extracted feature keys and orphan entities on v2.6 migration
- **WHEN** a config entry at version 2.5 contains legacy auto-start/stop, heating-failure detection, or auto-fan keys and orphaned core entities
- **THEN** migration removes those obsolete keys from entry data, deletes orphaned core registry entities for that entry, and logs a warning if removed features had been enabled
