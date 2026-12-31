## ADDED Requirements

### Requirement: Observed activity of a regulated valve
A regulated valve SHALL be observed active when its known reported opening is strictly greater than `100 - max_closing_degree`. At or below that closed-position limit it SHALL be considered inactive. An unknown or unavailable opening SHALL NOT be included among known active valves or treated as proof of physical closure.

#### Scenario: Opening equals the configured closed position
- **GIVEN** `max_closing_degree` is 80 and the reported valve opening is 20
- **WHEN** observed valve activity is evaluated
- **THEN** the valve is considered inactive

#### Scenario: Opening exceeds the configured closed position
- **GIVEN** `max_closing_degree` is 80 and the reported valve opening is 21
- **WHEN** observed valve activity is evaluated
- **THEN** the valve is considered active

#### Scenario: Opening is unavailable
- **GIVEN** the reported valve opening is `unknown` or `unavailable`
- **WHEN** observed valve activity is evaluated
- **THEN** the valve is not included in the known active valve list

### Requirement: Direct-valve thermostat exposes observed valves
A direct-valve `over_climate` thermostat SHALL expose the identifiers of observed-active regulated valves in `device_actives`, regardless of its effective mode or the associated climate's action and mode. Its `is_device_active` SHALL be true exactly when that list is nonempty. The reported opening SHALL NOT be described as proof of physical position or heat transfer.

#### Scenario: Valve remains open when its climate is off
- **GIVEN** a regulated valve is observed active and its associated climate is in `VThermHvacMode_OFF`
- **WHEN** observed activity is evaluated
- **THEN** the valve identifier appears in `device_actives` and `is_device_active` is true

#### Scenario: Valve remains visible in sleep
- **GIVEN** a direct-valve thermostat is sleeping and its valve reports an opening above the closed-position limit
- **WHEN** observed activity is evaluated
- **THEN** the valve identifier appears in `device_actives` and `is_device_active` is true

### Requirement: Boiler eligibility uses each climate and valve pair
In effective `VThermHvacMode_HEAT` or `VThermHvacMode_COOL`, a direct-valve thermostat SHALL include an observed-active valve in `devices_calling_for_boiler` unless the calculated thermal demand is zero or its own associated climate is in `VThermHvacMode_OFF`. An unavailable or unknown climate mode SHALL NOT prevent a known open valve from being eligible when the calculated demand is positive. The climate's reported `hvac_action` SHALL NOT decide valve activity.

#### Scenario: Climate is idle while its valve is open
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has positive calculated demand, a valve above its closed-position limit, and its associated climate is in `VThermHvacMode_HEAT` reporting `HVACAction.IDLE`
- **WHEN** boiler eligibility is evaluated
- **THEN** the valve is included in `devices_calling_for_boiler`

#### Scenario: Climate reports heating but its valve is closed
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has a valve at its closed-position limit and its associated climate reports `HVACAction.HEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** the valve is not included in `devices_calling_for_boiler`

#### Scenario: Open valve is paired with an off climate
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has an observed-active valve whose associated climate is in `VThermHvacMode_OFF`
- **WHEN** boiler eligibility is evaluated
- **THEN** the valve remains in `device_actives` but is not included in `devices_calling_for_boiler`

#### Scenario: Open valve is paired with an unavailable climate
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has positive calculated demand and an observed-active valve whose associated climate mode is `VThermHvacMode_UNKNOWN` or `VThermHvacMode_UNAVAILABLE`
- **WHEN** boiler eligibility is evaluated
- **THEN** the valve is included in `devices_calling_for_boiler`

#### Scenario: Valve opening is unknown
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has a valve whose opening is `unknown` or `unavailable`
- **WHEN** boiler eligibility is evaluated
- **THEN** the valve is not included in `devices_calling_for_boiler`

#### Scenario: Climate and valve from different pairs do not combine
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has one open valve paired with a climate in `VThermHvacMode_OFF` and another closed valve paired with a climate in `VThermHvacMode_HEAT`
- **WHEN** boiler eligibility is evaluated
- **THEN** neither valve is included in `devices_calling_for_boiler`

#### Scenario: Open valve does not call while a zero-demand closure is pending
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` is not recalibrating and has a single observed-active valve paired with a climate in `VThermHvacMode_HEAT`
- **WHEN** the calculated heat demand becomes zero while the valve still reports an opening above the closed-position limit
- **THEN** the valve remains in `device_actives` but is removed from `devices_calling_for_boiler`, and the thermostat continues to report `HVACAction.HEATING`

#### Scenario: Open valve calls again when demand returns
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has zero calculated heat demand and an observed-active valve paired with a climate in `VThermHvacMode_HEAT`
- **WHEN** the calculated heat demand becomes positive while the reported valve opening remains unchanged
- **THEN** the valve is included in `devices_calling_for_boiler`

### Requirement: Direct-valve action reflects the paired climate mode
Outside `VThermHvacMode_SLEEP` and recalibration, valve action SHALL be estimated from the paired climate's mode and VTherm configuration, regardless of climate action or thermostat mode. An open valve yields `HVACAction.HEATING` in `VThermHvacMode_HEAT` and `HVACAction.COOLING` in `VThermHvacMode_COOL`; a closed valve yields `HVACAction.IDLE` in either mode. An open valve paired with an off, unknown, or unavailable climate yields an unknown action. This estimate does not prove heat transfer.

#### Scenario: Thermostat is off while climate and valve remain active
- **GIVEN** a thermostat is in `VThermHvacMode_OFF` with an observed-active valve paired with a climate in `VThermHvacMode_HEAT`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve remains in `device_actives`, `devices_calling_for_boiler` is empty, and the thermostat reports `HVACAction.HEATING`

#### Scenario: Open valve with an off climate has unknown action
- **GIVEN** a thermostat is in `VThermHvacMode_HEAT` with a single observed-active valve paired with a climate in `VThermHvacMode_OFF`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is not eligible for boiler demand and the thermostat's action is unknown

#### Scenario: Unavailable climate leaves valve direction unknown
- **GIVEN** a thermostat is in `VThermHvacMode_HEAT` with positive calculated demand and a single observed-active valve paired with an unavailable climate
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is eligible for boiler demand but the thermostat's action is unknown

#### Scenario: Closed valve with an active climate is idle
- **GIVEN** a thermostat is in `VThermHvacMode_HEAT` with a single closed valve paired with a climate in `VThermHvacMode_HEAT`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is not eligible for boiler demand and the thermostat's action is `HVACAction.IDLE`

#### Scenario: Direction follows the paired climate
- **GIVEN** a thermostat is in `VThermHvacMode_HEAT` with an observed-active valve paired with a climate in `VThermHvacMode_COOL`
- **WHEN** the thermostat computes its action
- **THEN** the pair contributes `HVACAction.COOLING`

#### Scenario: Known direction is not masked by unknown direction
- **GIVEN** one observed-active valve is paired with a climate in `VThermHvacMode_HEAT` and another is paired with an unavailable climate
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Opposite valve directions conflict
- **GIVEN** one observed-active valve is paired with a climate in `VThermHvacMode_HEAT` and another is paired with a climate in `VThermHvacMode_COOL`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

### Requirement: Closed valve action with an off or unavailable climate
Outside `VThermHvacMode_SLEEP` and recalibration, a closed valve paired with a climate in `VThermHvacMode_OFF` SHALL contribute `HVACAction.OFF`. If the paired climate mode is `VThermHvacMode_UNKNOWN` or `VThermHvacMode_UNAVAILABLE`, the closed valve SHALL contribute an unknown action.

#### Scenario: Closed valve with an off climate
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has a single closed valve paired with a climate in `VThermHvacMode_OFF`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is not active or eligible for boiler demand and the thermostat's `hvac_action` is `HVACAction.OFF`

#### Scenario: Closed valve with an unknown or unavailable climate
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has a single closed valve paired with a climate in `VThermHvacMode_UNKNOWN` or `VThermHvacMode_UNAVAILABLE`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is not active or eligible for boiler demand and the thermostat's action is unknown

### Requirement: Direct-valve action with an automatic climate mode
Outside `VThermHvacMode_SLEEP` and recalibration, a closed valve paired with a climate in `VThermHvacMode_AUTO` or `VThermHvacMode_HEAT_COOL` SHALL contribute `HVACAction.IDLE`. In either automatic mode, an observed-active valve SHALL contribute `HVACAction.HEATING` when `ac_mode` is false and `HVACAction.COOLING` when it is true. These configuration-based estimates do not prove the actual direction of heat transfer.

#### Scenario: Automatic climate with an open heating valve
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` has `ac_mode` disabled, positive calculated demand, and a single observed-active valve paired with a climate in `VThermHvacMode_AUTO` or `VThermHvacMode_HEAT_COOL`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is active and eligible for boiler demand, and the thermostat reports `HVACAction.HEATING`

#### Scenario: Automatic climate with an open cooling valve
- **GIVEN** a thermostat in `VThermHvacMode_COOL` has `ac_mode` enabled, positive calculated demand, and a single observed-active valve paired with a climate in `VThermHvacMode_AUTO` or `VThermHvacMode_HEAT_COOL`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is active and eligible for boiler demand, and the thermostat reports `HVACAction.COOLING`

#### Scenario: Automatic climate with a closed valve
- **GIVEN** a thermostat has a single closed valve paired with a climate in `VThermHvacMode_AUTO` or `VThermHvacMode_HEAT_COOL`
- **AND** the thermostat is not in `VThermHvacMode_SLEEP` or recalibrating
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is not active or eligible for boiler demand and the thermostat reports `HVACAction.IDLE`

#### Scenario: Automatic climate remains active while thermostat is off
- **GIVEN** a thermostat in `VThermHvacMode_OFF` has `ac_mode` disabled and a single observed-active valve paired with a climate in `VThermHvacMode_AUTO` or `VThermHvacMode_HEAT_COOL`
- **WHEN** observed activity, boiler eligibility, and action are evaluated
- **THEN** the valve is active but not eligible for boiler demand, and the thermostat reports `HVACAction.HEATING`

### Requirement: Direct-valve activity during recalibration
During valve recalibration, a direct-valve thermostat SHALL expose observed-active valves according to their reported opening while reporting `hvac_action` as `HVACAction.OFF` and contributing no devices to central boiler demand. When recalibration ends and the saved requested state has been restored, the thermostat SHALL recalculate its observed activity, boiler eligibility, and action from the restored state and available underlying observations.

#### Scenario: Recalibration forces an open valve without boiler eligibility
- **GIVEN** a direct-valve thermostat is recalibrating and a valve reports an opening above its closed-position limit while its associated climate is in `VThermHvacMode_HEAT`
- **WHEN** activity and action are evaluated
- **THEN** the valve appears in `device_actives`, `is_device_active` is true, `devices_calling_for_boiler` is empty, `is_calling_for_boiler` is false, and `hvac_action` is `HVACAction.OFF`

#### Scenario: Activity and calls are recalculated after recalibration
- **GIVEN** recalibration has finished and the saved requested state has been restored
- **WHEN** activity, boiler eligibility, and action are evaluated
- **THEN** the thermostat applies the normal rules to the restored state and available underlying observations

## MODIFIED Requirements

### Requirement: Seasonal sleep mode for valve thermostats
The `set_hvac_mode_sleep` service SHALL be supported only by `over_valve` and direct-valve `over_climate` thermostats, setting internal mode to `VThermHvacMode_SLEEP` (exposed as the legacy off state in Home Assistant), requesting 100% raw valve opening subject to configured valve limits, reporting `hvac_action` as `HVACAction.OFF`, and contributing no active devices to central boiler demand.

#### Scenario: Sleep mode opens valve without activating boiler or energy accounting
- **WHEN** `set_hvac_mode_sleep` is called on an `over_valve` thermostat
- **THEN** the thermostat sends a 100% raw valve opening request (subject to entity limits), reports `hvac_action` as `HVACAction.OFF`, reports no active devices to the central boiler, and records off reason `hvac_off_sleep_mode`

#### Scenario: Sleep mode on non-valve thermostat rejected
- **WHEN** `set_hvac_mode_sleep` is called on an `over_switch` or setpoint-only `over_climate` thermostat
- **THEN** the service raises a not-implemented error

#### Scenario: Direct-valve sleep exposes opening without boiler eligibility
- **GIVEN** a direct-valve `over_climate` thermostat in sleep mode has a valve reported open above its closed-position limit
- **WHEN** observed activity and boiler eligibility are evaluated
- **THEN** the valve is listed in `device_actives`, `is_device_active` is true, `devices_calling_for_boiler` is empty, `is_calling_for_boiler` is false, and `hvac_action` is `HVACAction.OFF`
