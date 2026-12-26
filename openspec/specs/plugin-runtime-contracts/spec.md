# Plugin Runtime Contracts

## Purpose

Defines the core-side runtime contracts exposed through `vtherm_api` for external plugins: registries and late attachment, fault-isolated hooks, cycle command receipts, inhibition gating, external demands with induced-command reports and underlying observations, externalized feature slots, and the central boiler decider.

## Requirements

### Requirement: Plugin registries and late attachment without reload
The integration SHALL maintain shared registries for proportional algorithms, feature managers, and dashboard UI plugins, validate non-empty registration names, attach newly registered feature managers to already started thermostats without reloading them, prioritize external managers over internal managers sharing the same stable name, and preserve the shared registry across entry unloads while plugins remain registered.

#### Scenario: Feature manager registers after thermostat startup
- **GIVEN** a running thermostat that has already completed startup
- **WHEN** an external plugin registers a feature manager factory supporting that thermostat
- **THEN** the thermostat instantiates, initializes, starts listening on, and restores state for that manager without reloading the thermostat or restarting underlyings

#### Scenario: External manager takes precedence by stable name
- **GIVEN** an external feature manager registered under the same stable name as a core manager
- **WHEN** the thermostat looks up a feature manager by that stable name
- **THEN** the external manager is returned

### Requirement: Fault-isolated and timeout-guarded plugin hooks
The core SHALL invoke optional plugin hooks only on configured managers in registration order, enforcing a 10-second timeout on async hooks and isolating all exceptions so that core commands always proceed; hooks SHALL include synchronous setpoint and calibration-offset modifiers, before-HVAC-mode notifications, before-valve-write interception, after-valve-command notifications, and per-underlying power command notifications.

#### Scenario: Slow or failing async plugin hook does not block core command
- **GIVEN** a configured external manager whose before-HVAC-mode hook raises an error or exceeds 10 seconds
- **WHEN** the thermostat sends an HVAC mode command to an underlying climate
- **THEN** the core logs the timeout or error and still executes the underlying HVAC mode command

#### Scenario: Synchronous setpoint modifier returning invalid value is ignored
- **GIVEN** a configured setpoint modifier returning `None`, a boolean, or `NaN`
- **WHEN** an `over_climate` thermostat adjusts a regulated temperature
- **THEN** the invalid return value is ignored and the previous regulated temperature is preserved

#### Scenario: Before-valve-write plugin takes over write
- **GIVEN** a configured before-valve-write hook that returns `handled: true` during normal valve regulation (not inhibited and not recalibrating)
- **WHEN** the thermostat prepares a valve opening write
- **THEN** the core skips writing the number entity itself, updates its last-sent opening tracking, and still dispatches after-valve-command notifications with `written_by_plugin: true`

### Requirement: Cycle scheduler command receipts
The cycle scheduler SHALL allow plugins to register command-receipt callbacks receiving applied `CYCLE_START` and `UPDATE` receipts echoing the opaque `request_id` along with requested versus applied power, timings, and alteration flags (`MIN_ON_OFF`, `VALVE_RETAINED`), omitting receipts when inhibited, deferred in pending state, stopped, cancelled, or shed.

#### Scenario: Switch cycle emits applied command receipt with alteration flag
- **GIVEN** a proportional algorithm plugin subscribed to command receipts that calls `start_cycle` with `request_id: 42` and a power level forced to zero by `minimal_activation_delay`
- **WHEN** the scheduler starts the cycle
- **THEN** the plugin receives a `CYCLE_START` receipt carrying `request_id: 42`, `applied_on_percent: 0.0`, and the `MIN_ON_OFF` alteration flag

### Requirement: Inhibition facade, command gate, reconciliation, and persistence
The integration SHALL expose `set_inhibition`, `unset_inhibition`, and `is_inhibition_started` (raising `InhibitionNotStartedError` before state restoration), force effective HVAC mode to `off` (`hvac_off_inhibition`) while closing the task-scoped underlying command gate, optionally stop underlyings on entry, reconcile underlyings in up to 3 passes on exit (rolling back to inhibited on error or cancellation), and persist inhibition state across restarts.

#### Scenario: Inhibition blocks underlying commands and stops devices when requested
- **GIVEN** a started, ready thermostat
- **WHEN** a plugin calls `set_inhibition` with `stop_underlyings: true`
- **THEN** the effective HVAC mode becomes `off` (`hvac_off_inhibition`), active cycles cancel and underlyings stop inside the entry transaction, and subsequent normal underlying commands are blocked

#### Scenario: Inhibition leaves underlyings untouched when stop is disabled
- **GIVEN** a started, ready thermostat with an active underlying
- **WHEN** a plugin calls `set_inhibition` with `stop_underlyings: false`
- **THEN** the effective HVAC mode becomes `off` (`hvac_off_inhibition`), no underlying stop command is sent on entry, and subsequent normal underlying commands are blocked

#### Scenario: Inhibition exit reconciles state and rolls back on failure
- **GIVEN** an inhibited thermostat where an underlying fails during exit reconciliation
- **WHEN** a plugin calls `unset_inhibition`
- **THEN** reconciliation rolls back to inhibited state with the command gate closed, records `exit_reconcile_failed`, and propagates the error

#### Scenario: Unfinished exit reconciliation restored safely after restart
- **GIVEN** a thermostat restarted while inhibition state was persisted in `EXIT_RECONCILING`
- **WHEN** the thermostat restores state on startup before managers or underlyings start
- **THEN** inhibition is restored as active with the command gate closed

### Requirement: External demand admission and rollback
External plugins SHALL submit state demands through an admission gate validating readiness, busy state, non-empty origin, intention revision, mode support, temperature bounds, and the automation lock (never user context), returning `APPLIED`, `UNCHANGED`, `NOT_READY`, `STALE`, or `REFUSED` and rolling back state on application failure unless superseded by a newer intention.

#### Scenario: Stale external demand rejected on revision mismatch
- **GIVEN** a ready thermostat whose intention revision has advanced to 5
- **WHEN** a plugin submits an external demand with `expected_revision: 4`
- **THEN** the demand is rejected with outcome `STALE` and reason `intention_changed` without mutating state

#### Scenario: Automation lock blocks external plugin demand
- **GIVEN** a locked thermostat with `lock_automations: true` and `lock_users: false`
- **WHEN** a plugin submits an external demand
- **THEN** the demand is rejected with outcome `REFUSED` and reason `locked`

### Requirement: Operation context, induced-command reports, and underlying observations
Climate commands induced under a task-scoped operation context SHALL report `SENT`, `ALREADY_IN_PLACE`, `BLOCKED`, `SHED`, or `FAILED` (preserving context across deferred resends without leaking to unrelated tasks), and post-initialization underlying climate state changes SHALL emit immutable observations.

#### Scenario: Induced command report reflects service gate outcome
- **GIVEN** an accepted external demand causing an underlying climate command while the thermostat is inhibited
- **WHEN** the induced underlying command executes
- **THEN** the plugin receives an induced-command report with outcome `BLOCKED` and matching `origin` and `demand_id`

### Requirement: Externalized auto-start/stop and heating-failure slots
The core SHALL provide generic slots for external `auto_start_stop` and `heating_failure_detection` feature managers: applying an external auto-start/stop stop mode during HVAC arbitration, optionally computing `over_climate` PI regulation without sending when `keep_regulating_when_stopped` is true (forcing the first send on restart), and feeding an external heating-failure manager's `is_detected` flag into Auto TPI cycle eligibility.

#### Scenario: Keep regulating while stopped by auto-start/stop plugin
- **GIVEN** an `over_climate` thermostat stopped (`off`, reason `hvac_off_auto_start_stop`) by an external `auto_start_stop` manager exposing `keep_regulating_when_stopped: true`
- **WHEN** control cycles run while stopped and then the plugin resumes heating
- **THEN** PI regulation continues updating internally without sending setpoints or calling setpoint modifiers while stopped, and forces an immediate regulated setpoint send upon restart

### Requirement: Central boiler decider registration
`vtherm_api` SHALL let one plugin register a central boiler decider and return the function that removes this registration. A second decider, an object that is not a decider (a class, or one whose `decide_central_boiler` is a coroutine function) and a core that does not consult a decider SHALL be refused with typed errors, leaving the registered decider in place.

#### Scenario: Second decider refused
- **GIVEN** a registered central boiler decider
- **WHEN** another plugin registers a decider
- **THEN** `CentralBoilerDeciderAlreadyRegisteredError` is raised and the first decider stays registered

#### Scenario: Remove function acts once
- **GIVEN** a decider registered and then removed with its remove function
- **WHEN** the same function is called again after another decider registered
- **THEN** the later registration is not removed

### Requirement: Central boiler decider calls from the event loop only
Registering, removing and requesting a central boiler decision SHALL be called from the Home Assistant event loop; from another thread they SHALL raise `RuntimeError` before changing anything.

#### Scenario: Request from another thread
- **GIVEN** a registered central boiler decider
- **WHEN** a plugin requests a decision from an executor thread
- **THEN** `RuntimeError` is raised, nothing is scheduled and the decider stays registered

### Requirement: Central boiler decision request
`request_central_boiler_decision` SHALL ask the core to decide again after the caller returns, and SHALL raise `CentralBoilerDeciderNotConfiguredError` when the central boiler has no activation or deactivation command or the central configuration is not loaded.

#### Scenario: Request while the central configuration is reloading
- **GIVEN** a registered decider and the central configuration unloaded
- **WHEN** the plugin requests a decision
- **THEN** `CentralBoilerDeciderNotConfiguredError` is raised and nothing is decided
