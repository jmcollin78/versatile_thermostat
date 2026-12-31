## MODIFIED Requirements

### Requirement: Central boiler demand aggregation
When central boiler control is enabled in central configuration, the integration SHALL subscribe to participating thermostats (`used_by_controls_central_boiler: true`) to maintain an active device count sensor and a total active power sensor. For climate thermostats the count SHALL sum `devices_calling_for_boiler`, not `device_actives`; other thermostat types SHALL retain their existing count behavior. Sleeping or recalibrating thermostats and direct-valve thermostats with zero calculated thermal demand SHALL contribute no count or active power. Other `over_climate` thermostats SHALL follow the power contribution rule below; other thermostat types SHALL contribute mean cycle power. Power SHALL be summed in watts and converted to the central power unit. Both contributions SHALL be recalculated after recalibration and restoration of the saved requested state and when direct-valve calculated demand changes.

#### Scenario: Sleeping valve thermostat excluded from boiler demand
- **GIVEN** a participating `over_valve` thermostat placed in `VThermHvacMode_SLEEP`
- **WHEN** boiler demand sensors recalculate
- **THEN** the sleeping thermostat contributes `0` active devices and `0` active power to central boiler demand

#### Scenario: Startup recount includes already-active underlyings
- **GIVEN** a participating thermostat whose underlying became active before its state change could be counted by the central boiler sensor
- **WHEN** all of the thermostat's underlyings finish initialization
- **THEN** the central boiler sensor recalculates from current participant states and includes the thermostat's eligible underlying count

#### Scenario: Each calling valve is counted
- **GIVEN** a participating direct-valve thermostat with positive calculated demand has two climate/valve pairs in `devices_calling_for_boiler`
- **WHEN** boiler demand sensors recalculate
- **THEN** the thermostat contributes two devices to the central boiler count

#### Scenario: Open sleeping valve does not call the boiler
- **GIVEN** a sleeping direct-valve thermostat exposes an open valve in `device_actives`
- **WHEN** boiler demand sensors recalculate
- **THEN** that valve contributes zero devices to the central boiler count

#### Scenario: Recalibrating thermostat does not call the boiler
- **GIVEN** a participating direct-valve thermostat is recalibrating with a reported-open valve
- **WHEN** boiler demand sensors recalculate
- **THEN** the thermostat contributes zero devices and zero active power to central boiler demand

#### Scenario: Boiler demand is recalculated after recalibration
- **GIVEN** a participating thermostat has completed recalibration and restored its saved requested state
- **WHEN** boiler demand sensors recalculate
- **THEN** its count and active power contributions are evaluated using the restored state and current observations

#### Scenario: Boiler eligibility changes while observed opening stays the same
- **GIVEN** a participating direct-valve thermostat in `VThermHvacMode_HEAT` has positive calculated demand and an observed-active valve whose associated climate is in `VThermHvacMode_OFF`
- **WHEN** the associated climate changes to `VThermHvacMode_HEAT` while the valve remains open
- **THEN** the central boiler count and power are recalculated from the updated boiler eligibility even though the observed-active device count did not change

#### Scenario: Zero demand excludes a reported-open valve from both boiler thresholds
- **GIVEN** a participating direct-valve thermostat in `VThermHvacMode_HEAT` has positive calculated demand and a reported-open valve paired with a climate in `VThermHvacMode_HEAT`
- **WHEN** the calculated demand becomes zero while the valve opening and the previously reported mean cycle power remain unchanged
- **THEN** the thermostat's contributions to the boiler's active-device count and active power are recalculated to zero

#### Scenario: Returning demand recalculates both boiler contributions
- **GIVEN** a participating direct-valve thermostat in `VThermHvacMode_HEAT` has zero calculated demand and a reported-open valve paired with a climate in `VThermHvacMode_HEAT`
- **WHEN** its calculated demand becomes positive while the valve opening remains unchanged
- **THEN** the thermostat's active-device count and active power contributions are recalculated under the normal rules

## ADDED Requirements

### Requirement: Climate thermostat power contribution to central boiler demand
An `over_climate` thermostat SHALL contribute its full `mean_cycle_power` to central boiler demand when `devices_calling_for_boiler` is nonempty, otherwise zero. Filtering SHALL NOT change calculated or displayed `mean_cycle_power`. Contribution SHALL be recalculated when that list changes, even if power is unchanged. User documentation SHALL explain why calculated power and boiler contribution can differ, including the zero- and single-calling-device cases.

#### Scenario: Positive calculated power with no calling valves
- **GIVEN** a participating direct-valve thermostat has a calculated mean cycle power of 300 W and no calling valves
- **WHEN** boiler demand sensors recalculate
- **THEN** the thermostat still displays 300 W and contributes 0 W to the boiler power threshold

#### Scenario: One of multiple valves calls
- **GIVEN** a participating direct-valve thermostat has a calculated mean cycle power of 300 W and several valves
- **AND** exactly one valve is in `devices_calling_for_boiler`
- **WHEN** boiler demand sensors recalculate
- **THEN** the thermostat contributes the full 300 W to the boiler power threshold

#### Scenario: The last calling valve stops calling
- **GIVEN** a participating direct-valve thermostat has a calculated mean cycle power of 300 W and one calling valve
- **WHEN** the last valve stops calling while the calculated mean cycle power remains unchanged
- **THEN** the thermostat's boiler power contribution is recalculated to 0 W and its displayed mean cycle power remains 300 W

#### Scenario: A valve starts calling
- **GIVEN** a participating direct-valve thermostat has a calculated mean cycle power of 300 W and no calling valves
- **WHEN** a valve starts calling while the calculated mean cycle power remains unchanged
- **THEN** the thermostat's boiler power contribution is recalculated to the full 300 W and its displayed mean cycle power remains 300 W

#### Scenario: Ventilation does not contribute power to boiler demand
- **GIVEN** a participating setpoint-controlled thermostat in `VThermHvacMode_FAN_ONLY` has a configured power of 300 W
- **AND** its underlying climate reports `HVACAction.FAN` and is observed active
- **WHEN** boiler demand sensors recalculate
- **THEN** the thermostat displays 300 W but contributes 0 W to the boiler power threshold

#### Scenario: Off thermostat with an active climate does not contribute power
- **GIVEN** a participating setpoint-controlled thermostat in `VThermHvacMode_OFF` displays a mean cycle power of 300 W
- **AND** its underlying climate remains observed active and reports `HVACAction.HEATING`
- **WHEN** boiler demand sensors recalculate
- **THEN** the displayed mean cycle power remains 300 W and the thermostat contributes 0 W to the boiler power threshold

#### Scenario: One of multiple climates calls
- **GIVEN** a participating setpoint-controlled thermostat has a mean cycle power of 300 W and several underlying climates
- **AND** exactly one climate is in `devices_calling_for_boiler`
- **WHEN** boiler demand sensors recalculate
- **THEN** the thermostat contributes the full 300 W to the boiler power threshold

#### Scenario: Climate boiler eligibility changes without a power change
- **GIVEN** a participating setpoint-controlled thermostat in `VThermHvacMode_FAN_ONLY` displays a mean cycle power of 300 W
- **AND** its underlying climate is in `VThermHvacMode_HEAT` reporting `HVACAction.HEATING`
- **WHEN** the thermostat changes to `VThermHvacMode_HEAT` while the underlying climate and mean cycle power remain unchanged
- **THEN** the thermostat's boiler power contribution is recalculated from 0 W to the full 300 W
