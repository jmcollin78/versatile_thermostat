## MODIFIED Requirements

### Requirement: Repair of incorrect underlying device state
When `repair_incorrect_state` is enabled, the thermostat SHALL check each underlying entity on control cycles starting 30 seconds after readiness, skip any underlying commanded within the last 10 seconds, re-send divergent switch state, climate HVAC mode, or valve opening (tolerance `0.5%`), and pause repairs for 4 cycles after 5 consecutive repair cycles before resetting and retrying. Incorrect-state repair SHALL be suspended for a direct-valve thermostat during its valve recalibration and SHALL resume under the normal rules after the saved state is restored.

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
