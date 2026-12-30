# Valve Control

## Purpose

Defines proportional valve opening and closing degree mapping, delta and period throttling with deferred recalculation, seasonal sleep mode, and valve recalibration for over-valve and direct-valve over-climate thermostats.

## Requirements

### Requirement: Opening and closing degree calculation
For any requested valve demand percentage in `[0, 100]`, the thermostat SHALL compute an integer opening degree from `opening_threshold_degree`, `min_opening_degrees`, `max_opening_degrees`, and `max_closing_degree`, mapping zero or sub-threshold demand to `100 - max_closing_degree`, linearly interpolating above threshold, enforcing the `100 - max_closing_degree` floor, and deriving closing degree as `100 - opening_degree`.

#### Scenario: Demand below opening threshold closes valve to max closing degree
- **GIVEN** a valve configured with `opening_threshold_degree` of 10 and `max_closing_degree` of 95
- **WHEN** the requested valve demand is 8%
- **THEN** the opening degree is set to 5 and, if a closing degree entity is configured, the closing degree is set to 95

#### Scenario: Demand above opening threshold interpolates between min and max opening
- **GIVEN** a valve configured with `opening_threshold_degree` of 0, `min_opening_degrees` of 20, `max_opening_degrees` of 80, and `max_closing_degree` of 100
- **WHEN** the requested valve demand is 50%
- **THEN** the opening degree is set to 50 and the closing degree is set to 50

#### Scenario: Unknown TRV degree entities seeded at startup
- **GIVEN** an `over_climate` valve-regulation thermostat whose opening or closing degree entity state is `unknown` at startup
- **WHEN** startup completes with valid valve bounds
- **THEN** the unknown degree entity is seeded once with the calculated closed-state degree

### Requirement: Valve delta and period filtering with deferred recalculation
Valve commands SHALL suppress small changes within the configured delta threshold (except initial sends and transitions to zero when below delta) and suppress non-forced updates occurring before `period_min` has elapsed, scheduling a deferred recalculation after 20 seconds when period-throttled.

#### Scenario: Small valve opening change ignored
- **GIVEN** an `over_valve` thermostat with `auto_regulation_dpercent` of 10 and current opening at 40%
- **WHEN** a new calculation produces 45%
- **THEN** the thermostat retains 40% and does not send a new number command

#### Scenario: Drop below delta threshold closes valve to zero
- **GIVEN** an `over_valve` thermostat with `auto_regulation_dpercent` of 10 and current opening at 20%
- **WHEN** a new calculation produces 5%
- **THEN** the valve opening is forced to 0% to allow full closure

#### Scenario: Update throttled by minimum period triggers deferred recalculation
- **GIVEN** a valve thermostat whose last valve calculation occurred less than `period_min` minutes ago
- **WHEN** a non-forced control cycle computes a new opening percentage
- **THEN** the previous opening is retained and a recalculation is scheduled 20 seconds later

### Requirement: Seasonal sleep mode for valve thermostats
The `set_hvac_mode_sleep` service SHALL be supported only by `over_valve` and direct-valve `over_climate` thermostats, setting internal mode to `sleep` (exposed as `off` in legacy state), requesting 100% raw valve opening subject to configured valve limits, and reporting `hvac_action` as `off` with zero active devices.

#### Scenario: Sleep mode opens valve without activating boiler or energy accounting
- **WHEN** `set_hvac_mode_sleep` is called on an `over_valve` thermostat
- **THEN** the thermostat sends a 100% raw valve opening request (subject to entity limits), reports `hvac_action` as `off`, reports no active devices to the central boiler, and records off reason `hvac_off_sleep_mode`

#### Scenario: Sleep mode on non-valve thermostat rejected
- **WHEN** `set_hvac_mode_sleep` is called on an `over_switch` or setpoint-only `over_climate` thermostat
- **THEN** the service raises a not-implemented error

### Requirement: Direct valve recalibration service
The `recalibrate_valves` service SHALL be available only on direct-valve `over_climate` thermostats, validate `delay_seconds` and valve entity states, reject concurrent or locked runs with a status message, and asynchronously cycle each valve from full open to full closed while blocking user and external state mutations until restoration.

#### Scenario: Successful valve recalibration sequence
- **GIVEN** an unlocked direct-valve `over_climate` thermostat with available opening degree entities
- **WHEN** `recalibrate_valves` is called with `delay_seconds` set to 60
- **THEN** the service returns immediately with an in-progress message, saves the requested state, turns the thermostat off for 5 seconds, sets underlying climates to `heat` for 60 seconds, drives valves to max opening for 60 seconds and then min opening for 60 seconds, and restores the saved requested state

#### Scenario: Recalibration rejected on unsupported thermostat type
- **WHEN** `recalibrate_valves` is called on an `over_switch`, `over_valve`, or non-valve `over_climate` thermostat
- **THEN** the service raises a validation error

#### Scenario: Concurrent recalibration or locked thermostat returns status message
- **GIVEN** a direct-valve `over_climate` thermostat that is locked or already running a recalibration
- **WHEN** `recalibrate_valves` is called
- **THEN** the service returns a status message indicating the lock or in-progress recalibration without starting a second sequence

### Requirement: Valve position while startup demand is pending
On startup or entry reload, an `over_valve` thermostat resuming heating SHALL preserve each open valve's reported position until demand is known. Explicit OFF and protective stops SHALL still take effect immediately.

#### Scenario: First target matches the reported opening
- **GIVEN** a valve reporting 100% while demand is pending
- **WHEN** the first calculated target is 100%
- **THEN** the thermostat sends no valve command during initialization or the first control cycle

#### Scenario: First target differs from the reported opening
- **GIVEN** a valve reporting 50% with a 3% opening threshold and a 0–100% opening range
- **WHEN** the first calculated demand is 50%
- **THEN** the thermostat sends a single command for the mapped opening of 48%

#### Scenario: First demand is zero
- **GIVEN** a valve reporting 2% with a 3% opening threshold and a 0% closing floor
- **WHEN** the first calculated demand is zero
- **THEN** the thermostat sends a single 0% command as soon as demand is known

#### Scenario: The valve becomes available after the first calculation
- **GIVEN** a thermostat with a calculated target of 60%
- **WHEN** the valve first reports an opening of 35%
- **THEN** the first control cycle sends a single 60% command without an intermediate close

#### Scenario: Thermostat switched off while demand is pending
- **GIVEN** an open valve with a 40% closing floor
- **WHEN** the thermostat is explicitly switched off before the first calculation
- **THEN** the thermostat commands 40% immediately
