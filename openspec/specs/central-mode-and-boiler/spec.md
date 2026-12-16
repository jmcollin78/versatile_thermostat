# Central Mode and Boiler

## Purpose

Defines global centralized mode control across opted-in thermostats and central boiler activation and deactivation driven by participating thermostats' active device counts and active power thresholds.

## Requirements

### Requirement: Centralized control mode across opted-in thermostats
The central configuration SHALL expose a `central_mode` select entity (restored across restarts, defaulting to `Auto`) offering `Auto`, `Stopped`, `Heat only`, `Cool only`, and `Frost protection`, and SHALL propagate changes to every thermostat with `use_central_mode` enabled while leaving opted-out thermostats unaffected.

#### Scenario: Central mode Stopped turns off opted-in thermostats only
- **GIVEN** Thermostat A with `use_central_mode: true` and Thermostat B with `use_central_mode: false`, both heating
- **WHEN** `central_mode` is set to `Stopped`
- **THEN** Thermostat A's effective HVAC mode becomes `off` with reason `hvac_off_central_mode`, while Thermostat B continues heating

#### Scenario: Central mode Frost protection forces heat and frost preset
- **GIVEN** an opted-in heating thermostat supporting `frost` preset whose requested mode is `heat`
- **WHEN** `central_mode` is set to `Frost protection`
- **THEN** the thermostat switches to `heat` with effective preset `frost` and ignores requests for other presets
- **AND** an opted-in thermostat without `frost` preset or `heat` support is forced to `off`

### Requirement: Central boiler demand aggregation
When central boiler control is enabled in central configuration, the integration SHALL subscribe to participating thermostats (`used_by_controls_central_boiler: true`) to maintain an active device count sensor (summing active underlyings, excluding sleeping thermostats) and a total active power sensor (summing mean cycle power in watts, converted to central power unit).

#### Scenario: Sleeping valve thermostat excluded from boiler demand
- **GIVEN** a participating `over_valve` thermostat placed in `sleep` mode
- **WHEN** boiler demand sensors recalculate
- **THEN** the sleeping thermostat contributes `0` active devices and `0` active power to central boiler demand

#### Scenario: Startup recount includes already-active underlyings
- **GIVEN** a participating thermostat whose underlying became active before its state change could be counted by the central boiler sensor
- **WHEN** all of the thermostat's underlyings finish initialization
- **THEN** the central boiler sensor recalculates from current participant states and includes the thermostat's active underlying count

### Requirement: Central boiler activation thresholds and startup guard
The central boiler manager SHALL activate the boiler when either `boiler_activation_threshold` (if `> 0`) is met by active device count (`>=`) or `boiler_power_activation_threshold` (if `> 0`) is met by total active power (`>=`), and deactivate it when no enabled threshold is met, suppressing all boiler decisions during startup or global reload until all participating thermostats finish initializing and both demand sensors report known values.

#### Scenario: Either device count or power threshold activates boiler
- **GIVEN** `boiler_activation_threshold` set to `2` and `boiler_power_activation_threshold` set to `500` W
- **WHEN** a single participating thermostat becomes active with `600` W mean cycle power
- **THEN** the central boiler demand is satisfied and the boiler activation sequence triggers

#### Scenario: Startup guard suppresses premature boiler switch
- **GIVEN** Home Assistant is starting up or `versatile_thermostat.reload` is in progress
- **WHEN** a participating thermostat initializes before reload completes
- **THEN** the central boiler manager defers evaluation until startup/reload finishes and demand values are known

### Requirement: Boiler activation delay and service execution
When activating the central boiler, the manager SHALL wait `central_boiler_activation_delay_sec` (cancelling immediately if demand drops and re-checking at expiry), dynamically render Jinja templates in `entity_id/domain.service[/attr:value]` service calls, defer calls while target entities are unavailable, emit `versatile_thermostat_central_boiler_event`, and retain 24-hour on-period history.

#### Scenario: Demand drops during activation delay cancels activation
- **GIVEN** `central_boiler_activation_delay_sec` set to 60 seconds and boiler demand rises above threshold
- **WHEN** demand falls back below threshold after 20 seconds
- **THEN** the delayed activation timer is cancelled and the boiler activation service is not called

#### Scenario: Unavailable boiler entity retried upon recovery
- **GIVEN** the central boiler target switch entity is currently `unavailable`
- **WHEN** central boiler thresholds require activation
- **THEN** the manager defers the service call and executes it automatically once the target entity becomes available

### Requirement: Boiler keep-alive refresh
When `keep_alive_boiler_delay_sec` is positive, the central boiler manager SHALL periodically re-send the last executed activation or deactivation service (re-evaluating Jinja templates), except while an activation delay is pending.

#### Scenario: Boiler keep-alive refreshes last commanded state
- **GIVEN** `keep_alive_boiler_delay_sec` set to 300 seconds and the central boiler is currently active with no pending activation delay
- **WHEN** 300 seconds elapse
- **THEN** the manager re-invokes the configured boiler activation service (re-evaluating any Jinja template)
