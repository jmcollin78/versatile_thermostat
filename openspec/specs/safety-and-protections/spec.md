# Safety and Protections

## Purpose

Defines stale-sensor safety mode for proportional thermostats, automatic repair of divergent underlying device states, and user/automation lock protection with optional PIN codes and auto-relock.

## Requirements

### Requirement: Stale temperature sensor safety mode
For active proportional thermostats whose calculated `on_percent >= safety_min_on_percent`, the thermostat SHALL enter safety mode when room temperature age (or outdoor temperature age when outdoor check is enabled) exceeds `safety_delay_min`, applying `safety_default_on_percent` (forcing `off` if `<= 0`, else the hidden `safety` preset), updating the safety binary sensor, and firing temperature and safety events.

#### Scenario: Stale room sensor triggers proportional safety mode
- **GIVEN** an active `over_switch` thermostat with `safety_delay_min=60`, `safety_min_on_percent=0.5`, `safety_default_on_percent=0.1`, and calculated demand `0.7`
- **WHEN** 65 minutes elapse since the last room temperature update
- **THEN** safety mode activates, effective power is forced to `0.1`, effective preset becomes `safety`, the safety binary sensor reports `on`, and temperature and safety start events are fired

#### Scenario: Last-seen sensor refreshes freshness and exits safety mode
- **GIVEN** a thermostat in safety mode with `last_seen_temperature_sensor_entity_id` configured
- **WHEN** the last-seen sensor updates to a valid non-unknown state
- **THEN** the room temperature freshness timestamp updates to the event's `last_updated` time and safety mode ends with a safety end event

#### Scenario: Safety mode never triggers on setpoint-only over-climate thermostats
- **GIVEN** a setpoint-only `over_climate` thermostat whose room temperature sensor has not updated for more than `safety_delay_min`
- **WHEN** safety evaluation runs
- **THEN** safety mode remains `off`

### Requirement: Runtime safety parameter service
The `set_safety` service SHALL update `delay_min`, `min_on_percent`, and `default_on_percent` at runtime on an unlocked thermostat and immediately re-evaluate safety and heating control.

#### Scenario: Updating safety default power to zero turns safety thermostat off
- **GIVEN** an unlocked proportional thermostat currently in safety mode with `default_on_percent=0.1`
- **WHEN** `set_safety` is called with `default_on_percent: 0.0`
- **THEN** the thermostat transitions its effective HVAC mode to `off` with reason `hvac_off_safety_detection`

### Requirement: Repair of incorrect underlying device state
When `repair_incorrect_state` is enabled, the thermostat SHALL check each underlying entity on control cycles starting 30 seconds after readiness, skip any underlying commanded within the last 10 seconds, re-send divergent switch state, climate HVAC mode, or valve opening (tolerance `0.5%`), and pause repairs for 4 cycles after 5 consecutive repair cycles before resetting and retrying.

#### Scenario: Divergent switch repaired after startup and grace delays
- **GIVEN** an `over_switch` thermostat with `repair_incorrect_state: true` that has been ready for over 30 seconds and last commanded its switch over 10 seconds ago
- **WHEN** the underlying switch is externally turned `off` while the cycle expects it `on` and a control cycle runs
- **THEN** the thermostat re-sends the turn-on command to repair the switch state

#### Scenario: Consecutive repair failures trigger cooldown pause
- **GIVEN** an underlying device that fails to adopt repaired state for 5 consecutive control cycles
- **WHEN** the 6th through 9th control cycles run
- **THEN** repair attempts are skipped with error logs, and repair attempts resume after the cooldown resets

### Requirement: Thermostat lock, code validation, and auto-relock
The `lock` and `unlock` services SHALL persist lock state across restarts, validate exact match of the 4-digit `lock_code` on both locking and unlocking when configured (raising an error on mismatch or when neither `lock_users` nor `lock_automations` is enabled), block configured user and/or automation mutation calls while allowing internal regulation and protections, and automatically re-lock after `auto_relock_sec` seconds when positive.

#### Scenario: Locked thermostat blocks user or automation changes while allowing window safety
- **GIVEN** a locked thermostat with `lock_users: true` and `lock_automations: true`
- **WHEN** a user calls `set_temperature` and separately a window sensor opens
- **THEN** the user's `set_temperature` call is ignored while the open-window action still turns the thermostat off

#### Scenario: Wrong code rejected on unlock and valid code arms auto-relock
- **GIVEN** a locked thermostat configured with `lock_code: "1234"` and `auto_relock_sec: 30`
- **WHEN** `unlock` is called with `"0000"`, and then called with `"1234"`
- **THEN** the first call raises an error keeping the thermostat locked, and the second call unlocks the thermostat and re-locks it automatically after 30 seconds
