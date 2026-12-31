# Climate Control and Self-Regulation

## Purpose

Defines underlying climate control, PI setpoint self-regulation modes, device temperature offset compensation, send filtering, delayed setpoint resend on mode change, external temperature synchronization, and fan/swing/humidity forwarding for over-climate thermostats.

## Requirements

### Requirement: PI setpoint self-regulation in heat and cool modes
In `heat` and `cool` modes, a setpoint-regulated `over_climate` thermostat SHALL adjust the target setpoint sent to underlying climates using a PI regulator with proportional error, bounded accumulated integral error, overheat protection on sign reversal, and outdoor temperature offset, according to the configured mode (`None`, `Slow`, `Light`, `Medium`, `Strong`, or YAML `Expert`).

#### Scenario: Regulated setpoint computed in heating mode
- **GIVEN** an `over_climate` thermostat in `heat` mode with `Medium` self-regulation (`kp=0.3`, `ki=0.05`, `k_ext=0.1`, `offset_max=2`) where room temperature is below target
- **WHEN** regulated temperature calculation runs
- **THEN** the calculated setpoint adds the clamped proportional, integral, and outdoor terms to the target temperature and rounds to the regulation step

#### Scenario: Overheat protection halves accumulated error on sign reversal
- **GIVEN** an `over_climate` thermostat with positive accumulated error and `overheat_protection` enabled
- **WHEN** room temperature rises above target so that the current error becomes negative
- **THEN** the regulator attenuates the accumulated error before accumulating the new step

#### Scenario: Non-heat/cool active modes send raw target
- **GIVEN** an `over_climate` thermostat operating in an active non-heat/cool mode other than `fan_only` or `dry` (such as `auto`)
- **WHEN** temperature control runs
- **THEN** the thermostat sends the raw target temperature without applying PI self-regulation

#### Scenario: Fan-only and dry modes do not send target temperature
- **GIVEN** an `over_climate` thermostat or underlying climate in `fan_only` or `dry` mode
- **WHEN** temperature control runs or `set_temperature` is invoked on that underlying climate
- **THEN** no `climate.set_temperature` service call is sent to the underlying climate

### Requirement: Runtime self-regulation mode change
The `set_auto_regulation_mode` service SHALL switch the self-regulation mode of a setpoint-regulated `over_climate` thermostat at runtime, resetting accumulated integral error and immediately recalculating and sending the regulated setpoint.

#### Scenario: Switching self-regulation mode resets integral error
- **WHEN** `set_auto_regulation_mode` is called with `Strong` on an `over_climate` thermostat
- **THEN** the PI regulator is recreated with `Strong` parameters (`offset_max=5`), accumulated error resets to zero, and a new regulated setpoint is evaluated

### Requirement: Device temperature offset, clamping, and send filtering
When sending a regulated setpoint to each underlying climate, the thermostat SHALL optionally add the difference between the device internal temperature and room temperature, round and clamp to the underlying climate's step and min/max range, suppress sends below `auto_regulation_dtemp` unless forced, and throttle non-forced sends within `auto_regulation_period_min` with a 20-second retry.

#### Scenario: Device internal temperature compensation applied
- **GIVEN** an `over_climate` thermostat with `auto_regulation_use_device_temp` enabled where room temperature is 19.0 °C, regulated target is 20.5 °C, and the underlying climate reports 21.0 °C internally
- **WHEN** the setpoint is prepared for that underlying climate
- **THEN** a +2.0 °C device offset is added before rounding and clamping to the device's supported temperature range

#### Scenario: Setpoint change within period threshold deferred
- **GIVEN** an `over_climate` thermostat whose last regulated send occurred less than `auto_regulation_period_min` minutes ago
- **WHEN** a non-forced control cycle computes a changed regulated setpoint
- **THEN** the send is skipped and retried automatically after 20 seconds

### Requirement: Delayed setpoint resend after underlying mode change
Whenever an underlying climate's HVAC mode is switched to `heat` or `cool`, the thermostat SHALL cancel any prior check timer and schedule a check 2 seconds later. The check SHALL send the setpoint only when the device is not in the expected mode, reports no setpoint, or reports a different setpoint, and SHALL do nothing for an unavailable device.

#### Scenario: Mode change to heat triggers follow-up setpoint send
- **GIVEN** an `over_climate` thermostat that commanded an underlying climate to switch to `heat` with a setpoint of 21 °C
- **WHEN** the check runs 2 seconds later and the underlying reports a setpoint of 18 °C
- **THEN** the thermostat sends a `set_temperature` command with the current regulated or target temperature

#### Scenario: Setpoint already reported is not sent again
- **GIVEN** an `over_climate` thermostat that commanded an underlying climate to switch to `heat` with a setpoint of 21 °C
- **WHEN** the check runs 2 seconds later, the underlying is in `heat` and reports a setpoint of 21 °C
- **THEN** no climate command is sent and the plugins are told the setpoint was already in place

#### Scenario: Pending mode is delivered with a setpoint the device already reports
- **GIVEN** an `over_climate` thermostat whose heat or cool decision has not been sent yet, and whose underlying already reports the setpoint of an external demand
- **WHEN** the external demand sets that setpoint
- **THEN** the thermostat sends one `set_temperature` command carrying the mode and the setpoint, and nothing is left for the check

#### Scenario: Setpoint not reported is sent
- **GIVEN** an `over_climate` thermostat whose underlying climate reports no target temperature
- **WHEN** the check runs 2 seconds after a switch to `heat`
- **THEN** the thermostat sends a `set_temperature` command

#### Scenario: Both bounds of a range device are compared
- **GIVEN** an underlying climate that supports a target temperature range and reports a low bound of 21 °C and a high bound of 23 °C
- **WHEN** the check runs for a setpoint of 21 °C
- **THEN** the thermostat sends a `set_temperature` command, because the high bound differs from the setpoint

#### Scenario: Setpoint rounded by the device step is compared after rounding
- **GIVEN** an underlying climate with a target temperature step of 0.5 that reports 23.5 °C after the thermostat commanded 23.3 °C
- **WHEN** the check runs
- **THEN** the setpoint to send is 23.5 °C, equal to the reported one, and no climate command is sent

#### Scenario: Setpoint not adopted by a lazy device is sent
- **GIVEN** an underlying climate that kept its previous setpoint after the thermostat commanded a new one
- **WHEN** the check runs 2 seconds later
- **THEN** the thermostat sends a `set_temperature` command

#### Scenario: Device in the wrong mode receives the mode then the setpoint
- **GIVEN** an `over_climate` thermostat expecting `heat` whose underlying reports `off` when the check runs, with a reported setpoint equal to the one to send
- **WHEN** the check runs
- **THEN** the thermostat sends `set_hvac_mode` then `set_temperature`, both awaited, in that order

#### Scenario: Unavailable device is left alone
- **GIVEN** an underlying climate that is unavailable or unknown when the check runs
- **WHEN** the check runs
- **THEN** no climate command is sent

#### Scenario: Mode still pending leaves with the setpoint
- **GIVEN** an `over_climate` thermostat whose heat or cool decision has not been sent yet when the check runs, and whose underlying reports the setpoint to send
- **WHEN** the check runs
- **THEN** the thermostat sends a `set_temperature` command

### Requirement: Bounded mode repair of an underlying that falls back to off
When `repair_incorrect_state` is enabled and an underlying climate reports `off` while `heat` or `cool` is expected, the thermostat SHALL repair the mode at most 3 times, then log a single warning and stop. The count restarts on a new `heat` or `cool` command from the thermostat, or when the last repair is more than 5 minutes old.

#### Scenario: Device that falls back to off after each repair
- **GIVEN** an `over_climate` thermostat expecting `heat` with `repair_incorrect_state` enabled, whose underlying returns to `heat` after each repair and reports `off` again one second later
- **WHEN** the underlying has reported `off` after 3 repairs sent within 5 minutes of each other
- **THEN** no further mode command is sent and a single warning is logged

#### Scenario: Isolated off after a long stable period
- **GIVEN** an `over_climate` thermostat expecting `heat` whose last mode repair was sent more than 5 minutes ago
- **WHEN** the underlying reports `off`
- **THEN** the thermostat repairs the mode, even if 3 repairs were already sent before that period

#### Scenario: New command from the thermostat restarts the count
- **GIVEN** an `over_climate` thermostat that stopped repairing after 3 repairs
- **WHEN** the thermostat sends a new `heat` or `cool` command to the underlying
- **THEN** a later `off` report is repaired again

### Requirement: Internal device temperature synchronization
When internal device temperature synchronization is enabled, an `over_climate` thermostat SHALL update each mapped number entity on room temperature changes and at least every 30 minutes during control cycles, either as a computed calibration offset (when changed) or as the clamped room temperature directly (on every trigger).

#### Scenario: Calibration offset mode sends only when offset changes
- **GIVEN** an `over_climate` thermostat configured with `sync_device_internal_temp` and `sync_with_calibration` enabled
- **WHEN** room temperature changes and the computed calibration offset differs from the entity's current offset
- **THEN** the clamped offset rounded to the entity step is written to the calibration number entity

#### Scenario: Direct temperature mode refreshes periodically
- **GIVEN** an `over_climate` thermostat configured with `sync_device_internal_temp` enabled and `sync_with_calibration` disabled
- **WHEN** 30 minutes have elapsed since the last synchronization during a control cycle
- **THEN** the clamped room temperature is re-sent to each synchronization number entity

### Requirement: Fan, swing, humidity, and action forwarding
An `over_climate` thermostat SHALL mirror supported features, fan modes, swing modes, and auxiliary heat capabilities from its first underlying climate, forward fan/swing/humidity/aux-heat commands to all underlying climates (throttling fan commands within 2 seconds of a prior command), and derive `hvac_action` from normalized underlying actions using the specified aggregation and simulation rules.

#### Scenario: Fan command propagated to all underlying climates
- **GIVEN** an `over_climate` thermostat controlling two underlying climate entities
- **WHEN** a user sets `fan_mode` to `high`
- **THEN** both underlying climate entities receive the `set_fan_mode` command for `high`

#### Scenario: Simulated HVAC action when underlying omits hvac_action
- **GIVEN** an underlying climate in `VThermHvacMode_HEAT` whose state omits `hvac_action` while its target temperature exceeds its current temperature
- **WHEN** the thermostat computes its effective `hvac_action`
- **THEN** the thermostat reports `HVACAction.HEATING`

#### Scenario: Off thermostat still reports observed underlying heating
- **GIVEN** a thermostat in `VThermHvacMode_OFF` with an underlying climate in `VThermHvacMode_HEAT` reporting `HVACAction.HEATING`
- **WHEN** the thermostat computes its effective `hvac_action`
- **THEN** it reports `HVACAction.HEATING` without contributing to boiler demand

### Requirement: Observed climate thermostat activity
An `over_climate` thermostat SHALL expose `device_actives` as the identifiers of known active underlying devices, `nb_device_actives` as the list length, and `is_device_active` as true exactly when that list is nonempty. These observations SHALL be independent of the thermostat's effective mode. An unknown underlying activity SHALL NOT be included or treated as proof of physical inactivity.

#### Scenario: Thermostat off while an underlying climate is heating
- **GIVEN** an `over_climate` thermostat in `VThermHvacMode_OFF` and an underlying climate in `VThermHvacMode_HEAT` reporting `HVACAction.HEATING`
- **WHEN** observed activity is evaluated
- **THEN** the underlying climate appears in `device_actives` and `is_device_active` is true

#### Scenario: Ventilation is observed activity but not eligible for boiler demand
- **GIVEN** an underlying climate in a mode other than `VThermHvacMode_OFF` reporting `HVACAction.FAN`
- **WHEN** observed activity and boiler eligibility are evaluated
- **THEN** the climate appears in `device_actives` but not in `devices_calling_for_boiler`

#### Scenario: Underlying climate is unavailable
- **GIVEN** an underlying climate is `unknown` or `unavailable`
- **WHEN** observed activity is evaluated
- **THEN** the climate is not included in `device_actives` solely on the basis of its unavailable state

### Requirement: Observed activity of an underlying climate
An underlying climate in a known mode other than `VThermHvacMode_OFF` SHALL be considered observed active when its effective action is known and is neither `HVACAction.IDLE` nor `HVACAction.OFF`. An unknown action (a value that is not a Home Assistant `HVACAction` member) SHALL NOT be treated as known activity.
`HVACAction.PREHEATING` SHALL be normalized to `HVACAction.HEATING`. `HVACAction.DEFROSTING` SHALL remain a known effective action and SHALL be considered observed active.

#### Scenario: Underlying climate reports cooling
- **GIVEN** an underlying climate in a mode other than `VThermHvacMode_OFF` reports `HVACAction.COOLING`
- **WHEN** observed activity is evaluated
- **THEN** the climate is considered active

#### Scenario: Underlying climate reports idle
- **GIVEN** an underlying climate in a mode other than `VThermHvacMode_OFF` reports `HVACAction.IDLE`
- **WHEN** observed activity is evaluated
- **THEN** the climate is considered inactive

#### Scenario: Preheating is normalized to heating
- **GIVEN** an underlying climate in a known mode other than `VThermHvacMode_OFF` reports `HVACAction.PREHEATING`
- **WHEN** its effective action and observed activity are evaluated
- **THEN** its effective action is `HVACAction.HEATING` and the climate is considered active

#### Scenario: Defrosting is known observed activity
- **GIVEN** an underlying climate in a known mode other than `VThermHvacMode_OFF` reports `HVACAction.DEFROSTING`
- **WHEN** its effective action and observed activity are evaluated
- **THEN** its effective action is `HVACAction.DEFROSTING` and the climate is considered active

### Requirement: Underlying climate off mode takes precedence
For an underlying climate in `VThermHvacMode_OFF`, the thermostat SHALL consider the climate inactive and SHALL treat its effective action as `HVACAction.OFF`, even when the climate reports a contradictory action.

#### Scenario: Climate reports heating while off
- **GIVEN** an underlying climate in `VThermHvacMode_OFF` reporting `HVACAction.HEATING`
- **WHEN** its activity and effective action are evaluated
- **THEN** it is not included in `device_actives` or `devices_calling_for_boiler`, and its effective action is `HVACAction.OFF`

### Requirement: Separate boiler eligibility from observed activity
An `over_climate` thermostat SHALL expose `devices_calling_for_boiler` and SHALL expose `is_calling_for_boiler` as true exactly when that list is nonempty. In `VThermHvacMode_HEAT`, `VThermHvacMode_COOL`, and the currently supported `VThermHvacMode_AUTO`, a setpoint-controlled thermostat SHALL include an underlying climate with effective action `HVACAction.HEATING` or `HVACAction.COOLING`, even if its action differs from the thermostat's requested direction.

#### Scenario: Climate cools while thermostat requests heat
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` and an underlying climate reporting effective action `HVACAction.COOLING`
- **WHEN** boiler eligibility is evaluated
- **THEN** the climate appears in `devices_calling_for_boiler` and `is_calling_for_boiler` is true

#### Scenario: Automatic mode retains its current thermal participation
- **GIVEN** a thermostat in `VThermHvacMode_AUTO` and an underlying climate reporting effective action `HVACAction.HEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** the climate appears in `devices_calling_for_boiler`

#### Scenario: Preheating can call the boiler
- **GIVEN** a thermostat in `VThermHvacMode_HEAT`, `VThermHvacMode_COOL`, or `VThermHvacMode_AUTO` and an underlying climate reporting `HVACAction.PREHEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** the effective action is `HVACAction.HEATING` and the climate appears in `devices_calling_for_boiler`

#### Scenario: Nonthermal action is not eligible for boiler demand
- **GIVEN** an underlying climate reporting effective action `HVACAction.FAN`, `HVACAction.DRYING`, or `HVACAction.DEFROSTING`
- **WHEN** boiler eligibility is evaluated
- **THEN** that climate is not included in `devices_calling_for_boiler`

### Requirement: Nonthermal thermostat modes suppress boiler eligibility
An `over_climate` thermostat in effective mode `VThermHvacMode_OFF`, `VThermHvacMode_SLEEP`, `VThermHvacMode_FAN_ONLY`, or `VThermHvacMode_DRY` SHALL expose an empty `devices_calling_for_boiler` list and `is_calling_for_boiler` as false, irrespective of observed underlying activity.

#### Scenario: Off thermostat has a heating underlying
- **GIVEN** a thermostat in `VThermHvacMode_OFF` and an underlying climate in `VThermHvacMode_HEAT` reporting `HVACAction.HEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** `devices_calling_for_boiler` is empty and `is_calling_for_boiler` is false

#### Scenario: Nonthermal thermostat mode suppresses a thermal call
- **GIVEN** a thermostat in `VThermHvacMode_FAN_ONLY` or `VThermHvacMode_DRY` and an underlying climate reporting `HVACAction.HEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** `devices_calling_for_boiler` is empty and `is_calling_for_boiler` is false

### Requirement: Missing climate action is simulated only from usable temperatures
When an underlying climate omits `hvac_action`, the thermostat SHALL simulate it using an available temperature pair and the climate mode. If no suitable temperature pair is available, the action SHALL be unknown and SHALL NOT make the climate eligible for boiler demand.

#### Scenario: Climate action cannot be simulated
- **GIVEN** a climate in `VThermHvacMode_HEAT` provides no `hvac_action` and neither device nor thermostat has a usable target and current temperature pair
- **WHEN** the action and boiler eligibility are evaluated
- **THEN** the climate's effective action is unknown and it is not included in `devices_calling_for_boiler`

### Requirement: Aggregate observed HVAC actions
Except during sleep and recalibration, the thermostat SHALL aggregate effective actions by priority: `HEATING` and `COOLING` conflict and precede nonthermal actions; without them, one of `FAN`, `DRYING`, or `DEFROSTING` precedes `IDLE`, which precedes `OFF`. Multiple different actions from that nonthermal set conflict. The thermostat SHALL ignore unknown actions; a conflict or no known actions SHALL yield unknown. The thermostat SHALL normalize `HVACAction.PREHEATING` to `HVACAction.HEATING`.

#### Scenario: Heating and idle
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.IDLE`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Preheating aggregates as heating
- **GIVEN** an underlying action is `HVACAction.PREHEATING`
- **WHEN** the thermostat aggregates its actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Heating and cooling conflict
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.COOLING`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Heating and unknown
- **GIVEN** one underlying action is `HVACAction.HEATING` and another is unknown
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Thermal action and fan
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.FAN`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Fan and drying conflict
- **GIVEN** two underlying actions are `HVACAction.FAN` and `HVACAction.DRYING`, with no thermal action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Defrosting and fan conflict
- **GIVEN** two underlying actions are `HVACAction.DEFROSTING` and `HVACAction.FAN`, with no heating or cooling action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Fan and idle
- **GIVEN** two underlying actions are `HVACAction.FAN` and `HVACAction.IDLE`, with no thermal action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.FAN`

#### Scenario: All known actions are off
- **GIVEN** every known underlying action is `HVACAction.OFF`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.OFF`

#### Scenario: Thermostat requests heat but underlying climates are off
- **GIVEN** a setpoint-controlled thermostat in `VThermHvacMode_HEAT` whose underlying climates are all known to be in `VThermHvacMode_OFF`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.OFF`, not `HVACAction.IDLE`

#### Scenario: No action is known
- **GIVEN** all underlying actions are unknown
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

### Requirement: Publish unknown HVAC action
When the thermostat's aggregated action is unknown, its `hvac_action` property SHALL return `None` and the published `hvac_action` state attribute SHALL be `null`.

#### Scenario: Conflicting actions are published as null
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.COOLING`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` property returns `None` and the published `hvac_action` state attribute is `null`

### Requirement: Per-device setpoint diagnostics
An `over_climate` thermostat SHALL expose each underlying climate's setpoint reference at `vtherm_over_climate.underlying_temperature_tracking.underlyings[entity_id].last_sent_temperature` without issuing device commands.

#### Scenario: Devices have different temperature steps
- **WHEN** the thermostat publishes attributes after applying different device steps
- **THEN** each entry contains its own normalized setpoint, which may differ from the room target

#### Scenario: No setpoint reference
- **WHEN** a configured climate has no setpoint reference
- **THEN** its entry contains a null value
