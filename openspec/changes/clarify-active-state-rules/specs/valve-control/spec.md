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
- **GIVEN** a regulated valve is observed active and its associated climate is `off`
- **WHEN** observed activity is evaluated
- **THEN** the valve identifier appears in `device_actives` and `is_device_active` is true

#### Scenario: Valve remains visible in sleep
- **GIVEN** a direct-valve thermostat is sleeping and its valve reports an opening above the closed-position limit
- **WHEN** observed activity is evaluated
- **THEN** the valve identifier appears in `device_actives` and `is_device_active` is true

### Requirement: HVAC calls use each climate and valve pair
In effective `heat` or `cool` mode, a direct-valve thermostat SHALL include an observed-active valve in `devices_calling_for_hvac` unless the calculated thermal demand is zero or its own associated climate is in `off` mode. An unavailable or unknown climate mode SHALL NOT prevent a known open valve from calling when the calculated demand is positive. The climate's reported `hvac_action` SHALL NOT decide valve activity.

#### Scenario: Climate is idle while its valve is open
- **GIVEN** a thermostat in `heat` mode has positive calculated demand, a valve above its closed-position limit, and its associated climate is in `heat` mode reporting `idle`
- **WHEN** HVAC calls are evaluated
- **THEN** the valve is included in `devices_calling_for_hvac`

#### Scenario: Climate reports heating but its valve is closed
- **GIVEN** a thermostat in `heat` mode has a valve at its closed-position limit and its associated climate reports `heating`
- **WHEN** HVAC calls are evaluated
- **THEN** the valve is not included in `devices_calling_for_hvac`

#### Scenario: Open valve is paired with an off climate
- **GIVEN** a thermostat in `heat` mode has an observed-active valve whose associated climate is in `off` mode
- **WHEN** HVAC calls are evaluated
- **THEN** the valve remains in `device_actives` but is not included in `devices_calling_for_hvac`

#### Scenario: Open valve is paired with an unavailable climate
- **GIVEN** a thermostat in `heat` mode has positive calculated demand and an observed-active valve whose associated climate is `unknown` or `unavailable`
- **WHEN** HVAC calls are evaluated
- **THEN** the valve is included in `devices_calling_for_hvac`

#### Scenario: Valve opening is unknown
- **GIVEN** a thermostat in `heat` mode has a valve whose opening is `unknown` or `unavailable`
- **WHEN** HVAC calls are evaluated
- **THEN** the valve is not included in `devices_calling_for_hvac`

#### Scenario: Climate and valve from different pairs do not combine
- **GIVEN** a thermostat in `heat` mode has one open valve paired with an `off` climate and another closed valve paired with a climate in `heat`
- **WHEN** HVAC calls are evaluated
- **THEN** neither valve is included in `devices_calling_for_hvac`

#### Scenario: Open valve does not call while a zero-demand closure is pending
- **GIVEN** a thermostat in `heat` mode is not recalibrating and has a single observed-active valve paired with a climate in `heat` mode
- **WHEN** the calculated heat demand becomes zero while the valve still reports an opening above the closed-position limit
- **THEN** the valve remains in `device_actives` but is removed from `devices_calling_for_hvac`, and the thermostat continues to report `hvac_action: heating`

#### Scenario: Open valve calls again when demand returns
- **GIVEN** a thermostat in `heat` mode has zero calculated heat demand and an observed-active valve paired with a climate in `heat` mode
- **WHEN** the calculated heat demand becomes positive while the reported valve opening remains unchanged
- **THEN** the valve is included in `devices_calling_for_hvac`

### Requirement: Direct-valve action reflects the paired climate mode
Outside sleep and recalibration, an observed-active valve paired with a climate in `heat` or `cool` SHALL contribute `heating` or `cooling` respectively, independently of the climate's action and thermostat mode. This estimate does not prove heat transfer. A closed valve paired with a climate in `heat` or `cool` SHALL contribute `idle`. An open valve paired with a climate in `off`, `unknown`, or `unavailable` SHALL contribute an unknown action.

#### Scenario: Thermostat is off while climate and valve remain active
- **GIVEN** a thermostat is in `off` mode with an observed-active valve paired with a climate in `heat` mode
- **WHEN** HVAC activity and action are evaluated
- **THEN** the valve remains in `device_actives`, `devices_calling_for_hvac` is empty, and the thermostat reports `hvac_action: heating`

#### Scenario: Open valve with an off climate has unknown action
- **GIVEN** a thermostat is in `heat` mode with a single observed-active valve paired with an `off` climate
- **WHEN** HVAC activity and action are evaluated
- **THEN** the valve does not call HVAC and the thermostat's action is unknown

#### Scenario: Unavailable climate leaves valve direction unknown
- **GIVEN** a thermostat is in `heat` mode with positive calculated demand and a single observed-active valve paired with an unavailable climate
- **WHEN** HVAC activity and action are evaluated
- **THEN** the valve calls HVAC but the thermostat's action is unknown

#### Scenario: Closed valve with an active climate is idle
- **GIVEN** a thermostat is in `heat` mode with a single closed valve paired with a climate in `heat` mode
- **WHEN** HVAC activity and action are evaluated
- **THEN** the valve does not call HVAC and the thermostat's action is `idle`

#### Scenario: Direction follows the paired climate
- **GIVEN** a thermostat is in `heat` mode with an observed-active valve paired with a climate in `cool` mode
- **WHEN** the thermostat computes its action
- **THEN** the pair contributes `cooling`

#### Scenario: Known direction is not masked by unknown direction
- **GIVEN** one observed-active valve is paired with a climate in `heat` mode and another is paired with an unavailable climate
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `heating`

#### Scenario: Opposite valve directions conflict
- **GIVEN** one observed-active valve is paired with a climate in `heat` mode and another is paired with a climate in `cool` mode
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

### Requirement: Direct-valve activity during recalibration
During valve recalibration, a direct-valve thermostat SHALL expose observed-active valves according to their reported opening while reporting `hvac_action` as `off` and contributing no HVAC calls to central boiler demand. When recalibration ends and the saved requested state has been restored, the thermostat SHALL recalculate its observed activity, HVAC calls, and action from the restored state and available underlying observations.

#### Scenario: Recalibration forces an open valve without an HVAC call
- **GIVEN** a direct-valve thermostat is recalibrating and a valve reports an opening above its closed-position limit while its associated climate is in `heat` mode
- **WHEN** activity and action are evaluated
- **THEN** the valve appears in `device_actives`, `is_device_active` is true, `devices_calling_for_hvac` is empty, `is_calling_for_hvac` is false, and `hvac_action` is `off`

#### Scenario: Activity and calls are recalculated after recalibration
- **GIVEN** recalibration has finished and the saved requested state has been restored
- **WHEN** activity, HVAC calls, and action are evaluated
- **THEN** the thermostat applies the normal rules to the restored state and available underlying observations

## MODIFIED Requirements

### Requirement: Seasonal sleep mode for valve thermostats
The `set_hvac_mode_sleep` service SHALL be supported only by `over_valve` and direct-valve `over_climate` thermostats, setting internal mode to `sleep` (exposed as `off` in legacy state), requesting 100% raw valve opening subject to configured valve limits, reporting `hvac_action` as `off`, and contributing no active devices to central boiler demand.

#### Scenario: Sleep mode opens valve without activating boiler or energy accounting
- **WHEN** `set_hvac_mode_sleep` is called on an `over_valve` thermostat
- **THEN** the thermostat sends a 100% raw valve opening request (subject to entity limits), reports `hvac_action` as `off`, reports no active devices to the central boiler, and records off reason `hvac_off_sleep_mode`

#### Scenario: Sleep mode on non-valve thermostat rejected
- **WHEN** `set_hvac_mode_sleep` is called on an `over_switch` or setpoint-only `over_climate` thermostat
- **THEN** the service raises a not-implemented error

#### Scenario: Direct-valve sleep exposes opening without calling HVAC
- **GIVEN** a direct-valve `over_climate` thermostat in sleep mode has a valve reported open above its closed-position limit
- **WHEN** observed activity and HVAC calls are evaluated
- **THEN** the valve is listed in `device_actives`, `is_device_active` is true, `devices_calling_for_hvac` is empty, `is_calling_for_hvac` is false, and `hvac_action` is `off`
