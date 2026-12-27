# Central Mode and Boiler

## Purpose

Defines global centralized mode control across opted-in thermostats and central boiler activation and deactivation driven by participating thermostats' active device counts and active power thresholds, or by a central boiler decider registered by a plugin.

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

#### Scenario: Selector accepts a mode immediately
- **GIVEN** one or more opted-in thermostats whose propagation is still pending
- **WHEN** a valid central mode is selected
- **THEN** the selector publishes the selected mode without waiting for every VTherm propagation to complete

#### Scenario: VTherms receive a central mode change concurrently
- **GIVEN** several opted-in VTherms
- **WHEN** the central mode changes
- **THEN** their state updates SHALL be started concurrently rather than one after another

#### Scenario: A newer request supersedes an unfinished request
- **GIVEN** a central mode propagation for `Frost protection` is still running
- **WHEN** `Auto` is selected before the first propagation completes
- **THEN** `Auto` SHALL remain the latest requested mode
- **AND** the VTherms SHALL ultimately be propagated with `Auto`
- **AND** the new request SHALL NOT be rejected or discarded

#### Scenario: Stale propagation cannot become final
- **GIVEN** multiple central mode propagation generations overlap
- **WHEN** an older propagation completes after a newer propagation
- **THEN** the older completion SHALL NOT leave any opted-in VTherm at the older mode
- **AND** the latest requested mode SHALL be applied again if necessary

#### Scenario: One VTherm failure does not stop other notifications
- **GIVEN** several opted-in VTherms
- **WHEN** one VTherm fails while applying a central mode
- **THEN** notification SHALL continue for the remaining VTherms

#### Scenario: A reloaded VTherm keeps the selected central mode
- **GIVEN** `central_mode` is `Heat only` and an opted-in `over_climate` VTherm whose requested mode is `auto`
- **WHEN** the config entry of this VTherm is reloaded
- **THEN** its first calculated state SHALL apply `Heat only`, with the requested mode, target temperature and preset preserved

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
Without a registered decider, the central boiler manager SHALL activate the boiler when `boiler_activation_threshold` (if `> 0`) is met by active device count (`>=`) or `boiler_power_activation_threshold` (if `> 0`) by total active power (`>=`), and deactivate it when no enabled threshold is met. All boiler decisions, by thresholds or decider, SHALL be suppressed during startup or global reload until all participating thermostats finish initializing and both demand sensors report known values.

#### Scenario: Either device count or power threshold activates boiler
- **GIVEN** `boiler_activation_threshold` set to `2` and `boiler_power_activation_threshold` set to `500` W
- **WHEN** a single participating thermostat becomes active with `600` W mean cycle power
- **THEN** the central boiler demand is satisfied and the boiler activation sequence triggers

#### Scenario: Startup guard suppresses premature boiler switch
- **GIVEN** Home Assistant is starting up or `versatile_thermostat.reload` is in progress
- **WHEN** a participating thermostat initializes before reload completes
- **THEN** the central boiler manager defers evaluation until startup/reload finishes and demand values are known

### Requirement: Boiler activation delay and service execution
When activating the central boiler, the manager SHALL wait `central_boiler_activation_delay_sec` (cancelling immediately if the decision turns off and re-checking at expiry), dynamically render Jinja templates in `entity_id/domain.service[/attr:value]` service calls, defer calls while target entities are unavailable, emit `versatile_thermostat_central_boiler_event`, and retain 24-hour on-period history.

#### Scenario: Demand drops during activation delay cancels activation
- **GIVEN** no registered decider, `central_boiler_activation_delay_sec` set to 60 seconds and boiler demand rises above threshold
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

### Requirement: Central boiler decision by a registered decider
When a plugin has registered a central boiler decider through `vtherm_api`, each central boiler decision, including the re-check at the end of an activation delay, SHALL ask it and apply an on or off answer in place of the thresholds; a `None` answer SHALL leave the decision to the thresholds. Commands, activation delay, deferred commands, keep-alive, event and on-period history SHALL work as for a threshold decision.

#### Scenario: Decider heats although the thresholds would not
- **GIVEN** a registered decider answering on, thresholds not met and a 30 second activation delay
- **WHEN** the central boiler decision runs
- **THEN** the activation delay starts and the boiler is activated when it ends, and the on period is recorded

#### Scenario: Decider stops the boiler although the thresholds would heat
- **GIVEN** a registered decider answering off while a threshold is met
- **WHEN** the central boiler decision runs
- **THEN** the boiler deactivation service is called

#### Scenario: No opinion leaves the decision to the thresholds
- **GIVEN** a registered decider answering `None`
- **WHEN** the central boiler decision runs
- **THEN** the boiler follows the thresholds and the event log line does not name the decider

#### Scenario: Change of mind during the activation delay
- **GIVEN** an activation delay started on the decider's on answer
- **WHEN** the decider answers off at the end of the delay, even though a threshold is met
- **THEN** the activation is cancelled

#### Scenario: Event log line names the decider
- **GIVEN** a registered decider whose answer switches the boiler
- **WHEN** the activation or deactivation is logged
- **THEN** the `NEW EVENT` line contains `decided by` followed by the module and class name of the decider

### Requirement: Failing or removed decider leaves the decision to the thresholds
A decider answer SHALL NOT be applied when the decider raises an exception, returns a value that is neither a boolean nor `None`, or is no longer registered when its answer returns; the thresholds SHALL decide and the failure SHALL be logged. Removing the decider SHALL hand the decision to the thresholds at once.

#### Scenario: Faulty decider never switches the boiler
- **GIVEN** a registered decider that raises an exception, with no threshold met
- **WHEN** the central boiler decision runs
- **THEN** the boiler is not activated and the error is logged

#### Scenario: Removal hands the boiler to the thresholds
- **GIVEN** a registered decider holding the boiler off while a threshold is met, with no activation delay
- **WHEN** the decider's registration is removed
- **THEN** a decision runs at once and activates the boiler from the thresholds

#### Scenario: Decider removing itself while answering is not obeyed
- **GIVEN** a decider that removes its own registration while answering and still answers off, while a threshold is met
- **WHEN** the central boiler decision runs
- **THEN** its answer is ignored and the thresholds activate the boiler

### Requirement: Requested central boiler decisions run after the caller
A decision requested by the decider, by its registration or by its removal SHALL run after the requesting code returns to the event loop, never nested inside another decision. A request made from inside the decider's own answer SHALL be refused, and that decision SHALL fall back to the thresholds.

#### Scenario: Decider following the boiler relay
- **GIVEN** a decider that answers off and requests a decision when the boiler relay turns on
- **WHEN** the activation turns the relay on, after the delay or at once
- **THEN** its request is decided after the activation and the boiler is turned off

#### Scenario: Request from inside the answer refused
- **GIVEN** a decider that requests a decision while answering off, with a threshold met
- **WHEN** the central boiler decision runs
- **THEN** the request is refused, the thresholds activate the boiler and no further decision is queued

### Requirement: Central boiler state held while the central configuration is unloaded
While the central configuration is unloaded, during its reload or with its central boiler turned off, a registered decider SHALL NOT be asked and a decision SHALL NOT switch the boiler: it keeps the state last applied, and no command is sent while that state is unknown. Without a registered decider the thresholds SHALL keep deciding.

#### Scenario: Central boiler turned off while the decider holds it on
- **GIVEN** a registered decider holding the boiler on while no threshold is met
- **WHEN** the central boiler is turned off in the central configuration
- **THEN** no boiler command is sent and the boiler stays on

#### Scenario: Thresholds decide during the unload without a decider
- **GIVEN** no registered decider, the boiler on by demand
- **WHEN** the demand drops while the central configuration is unloaded
- **THEN** the boiler is deactivated
