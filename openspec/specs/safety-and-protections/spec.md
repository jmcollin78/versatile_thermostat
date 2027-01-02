# Safety and Protections

## Purpose

Defines stale-sensor safety mode for proportional and device-temperature-synchronized thermostats, the expected state a cycling switch adopts at startup, automatic repair of divergent underlying device states, and user/automation lock protection with optional PIN codes and auto-relock.

## Requirements

### Requirement: Stale temperature sensor safety mode
For active proportional thermostats (`over_switch`, `over_valve`, and `over_climate` with direct valve control) whose calculated `on_percent >= safety_min_on_percent`, and for active heating `over_climate` thermostats configured with device temperature synchronization (`sync_device_internal_temp`), the thermostat SHALL enter safety mode when room temperature age (or outdoor temperature age when outdoor check is enabled) exceeds `safety_delay_min`. Proportional thermostats SHALL apply `safety_default_on_percent` (forcing `off` if `<= 0`, else the hidden `safety` preset). Synchronized `over_climate` thermostats SHALL stop sending stale device temperature updates and send the raw target setpoint (forcing `off` if `safety_default_on_percent <= 0`, else keeping heating active in the hidden `safety` preset so the underlying climate device can fall back to its internal sensor). Self-regulated `over_climate` thermostats without direct valve control or device temperature synchronization SHALL NOT enter safety mode.

#### Scenario: Stale room sensor triggers proportional safety mode
- **GIVEN** an active `over_switch` thermostat with `safety_delay_min=60`, `safety_min_on_percent=0.5`, `safety_default_on_percent=0.1`, and calculated demand `0.7`
- **WHEN** 65 minutes elapse since the last room temperature update
- **THEN** safety mode activates, effective power is forced to `0.1`, effective preset becomes `safety`, the safety binary sensor reports `on`, and temperature and safety start events are fired

#### Scenario: Direct-valve over-climate enters safety mode even when underlying climate reports idle
- **GIVEN** an active `over_climate` thermostat with direct valve control (`auto_regulation_valve`), `safety_delay_min=5`, `safety_min_on_percent=0.2`, `safety_default_on_percent=0.1`, calculated demand `1.0`, and an underlying climate reporting `idle`
- **WHEN** more than 5 minutes elapse since the last room temperature update
- **THEN** safety mode activates, effective preset becomes `safety`, and the valve opening is commanded to `10%`

#### Scenario: Synchronized over-climate stops sending stale device temperatures in safety mode
- **GIVEN** an active heating `over_climate` thermostat with `sync_device_internal_temp` enabled, `safety_delay_min=5`, and `safety_default_on_percent=0.1`
- **WHEN** more than 5 minutes elapse since the last room temperature update and periodic control cycles run
- **THEN** safety mode activates, effective HVAC mode remains `heat` with preset `safety`, no stale temperature or calibration offset is written to the synchronized entity, and synchronization resumes once a fresh temperature measurement arrives

#### Scenario: Last-seen sensor refreshes freshness and exits safety mode
- **GIVEN** a thermostat in safety mode with `last_seen_temperature_sensor_entity_id` configured
- **WHEN** the last-seen sensor updates to a valid non-unknown state
- **THEN** the room temperature freshness timestamp updates to the event's `last_updated` time and safety mode ends with a safety end event

#### Scenario: Safety mode never triggers on self-regulated over-climate thermostats without sync or valve control
- **GIVEN** a setpoint-only `over_climate` thermostat without device temperature synchronization or direct valve control whose room temperature sensor has not updated for more than `safety_delay_min`
- **WHEN** safety evaluation runs
- **THEN** safety mode remains `off`

### Requirement: Runtime safety parameter service
The `set_safety` service SHALL update `delay_min`, `min_on_percent`, and `default_on_percent` at runtime on an unlocked thermostat and immediately re-evaluate safety and heating control.

#### Scenario: Updating safety default power to zero turns safety thermostat off
- **GIVEN** an unlocked proportional thermostat currently in safety mode with `default_on_percent=0.1`
- **WHEN** `set_safety` is called with `default_on_percent: 0.0`
- **THEN** the thermostat transitions its effective HVAC mode to `off` with reason `hvac_off_safety_detection`

### Requirement: Repair of incorrect underlying device state
With `repair_incorrect_state` enabled, the thermostat SHALL check each underlying on control cycles starting 30 seconds after readiness and skip entities commanded within 10 seconds. It SHALL repair divergent switch state, climate mode, or valve opening (tolerance `0.5%`). After 5 consecutive repair cycles, it SHALL pause for 4 cycles, reset the count, and retry. Repair SHALL suspend during direct-valve recalibration and resume after saved-state restoration.

#### Scenario: Divergent switch repaired after startup and grace delays
- **GIVEN** an `over_switch` thermostat with `repair_incorrect_state: true` that has been ready for over 30 seconds and last commanded its switch over 10 seconds ago
- **WHEN** the underlying switch is externally turned `off` while the cycle expects it `on` and a control cycle runs
- **THEN** the thermostat re-sends the turn-on command to repair the switch state

#### Scenario: Consecutive repair failures trigger cooldown pause
- **GIVEN** an underlying device that fails to adopt repaired state for 5 consecutive control cycles
- **WHEN** the 6th through 9th control cycles run
- **THEN** repair attempts are skipped with error logs, and repair attempts resume after the cooldown resets

#### Scenario: Periodic cycle during valve recalibration
- **GIVEN** a direct-valve thermostat with incorrect-state repair enabled is recalibrating, its underlying climates are in `heat`, and its valves report full opening
- **WHEN** a control cycle runs before the opening delay has elapsed
- **THEN** incorrect-state repair sends no climate-mode or valve-position command
- **AND** incorrect-state repair does not shorten the configured opening delay
- **AND** the thermostat reports `hvac_action` as `off` and contributes no boiler demand

#### Scenario: Suspended cycles do not consume repair attempts
- **GIVEN** incorrect-state repair has a consecutive-repair count or cooldown in progress
- **WHEN** a control cycle occurs while the thermostat is recalibrating its valves
- **THEN** the suspended check does not change the repair count or advance the cooldown

#### Scenario: Repair resumes after recalibration
- **GIVEN** a direct-valve thermostat has completed recalibration and restored its saved requested state
- **WHEN** a later eligible control cycle observes an underlying state that diverges from the restored expectation
- **THEN** incorrect-state repair follows its normal startup, command-grace, and cooldown rules

### Requirement: Underlying switch expectation adoption and OFF safety
A cycling `over_switch` underlying SHALL keep its expected ON/OFF state unknown until the first state it can decode against its configured ON and OFF command values, adopt that observation without issuing any command, and stay inactive for keep-alive and repair while the expectation is unknown; it SHALL skip an ON repair while the thermostat HVAC mode is `off` or its demand (`on_percent`) is zero, and SHALL turn the switch off when the thermostat is `off` and the switch is observed active.

#### Scenario: First decodable observation is adopted without commanding
- **GIVEN** an `over_switch` underlying that has not yet received a decodable state
- **WHEN** the underlying reports a state matching its configured ON command value
- **THEN** the expected state becomes `on` and no command is sent to the switch

#### Scenario: Repair waits for a known expectation
- **GIVEN** an `over_switch` underlying whose expected state is still unknown while the switch reports `on`
- **WHEN** a control cycle triggers the repair check
- **THEN** no turn-on and no turn-off command is sent

#### Scenario: No ON repair behind an OFF thermostat or without demand
- **GIVEN** an `over_switch` thermostat that expects its switch `on` while the switch is observed `off`
- **WHEN** a control cycle runs while the thermostat HVAC mode is `off`, or while its `on_percent` is zero
- **THEN** the turn-on repair is skipped, and the switch stays off

#### Scenario: Active switch turned off when the thermostat is off
- **GIVEN** an `over_switch` thermostat whose underlying switch is observed active
- **WHEN** the initial state check runs while the thermostat HVAC mode is `off`
- **THEN** the switch is turned off, while an observed inactive switch on a heating thermostat is left untouched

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

### Requirement: Applied power reporting in safety mode
While safety mode is active, a proportional thermostat SHALL report the applied `on_percent` (`safety_default_on_percent`, capped by `max_on_percent`) in the `power_percent` attribute, the power percentage sensor and `mean_cycle_power`, and SHALL accumulate energy from that applied value. `calculated_on_percent` SHALL keep reporting the demand calculated by the algorithm.

#### Scenario: Power metrics follow the safety default
- **GIVEN** an `over_valve` thermostat with `device_power` 120 W, `safety_default_on_percent=0.1` and a calculated demand of `1.0`
- **WHEN** safety mode is active
- **THEN** the valve is commanded to 10%, `power_percent` and the power percentage sensor report 10, `mean_cycle_power` is 12 W and `calculated_on_percent` stays `1.0`

#### Scenario: Energy accumulates the applied power
- **GIVEN** the same thermostat in safety mode with a 5-minute cycle
- **WHEN** one cycle of energy is accumulated
- **THEN** cumulative energy increases by 1 Wh (12 W over 5 minutes)
