## MODIFIED Requirements

### Requirement: Central boiler demand aggregation
When central boiler control is enabled in central configuration, the integration SHALL subscribe to participating thermostats (`used_by_controls_central_boiler: true`) to maintain an active device count sensor and a total active power sensor. For climate thermostats the count SHALL sum `devices_calling_for_hvac`, not `device_actives`; other thermostat types SHALL retain their existing count behavior. Sleeping or recalibrating thermostats and direct-valve thermostats with zero calculated thermal demand SHALL contribute no count or active power. Otherwise power SHALL sum mean cycle power in watts, converted to the central power unit. Both contributions SHALL be recalculated after recalibration and restoration of the saved requested state and when direct-valve calculated demand changes.

#### Scenario: Sleeping valve thermostat excluded from boiler demand
- **GIVEN** a participating `over_valve` thermostat placed in `sleep` mode
- **WHEN** boiler demand sensors recalculate
- **THEN** the sleeping thermostat contributes `0` active devices and `0` active power to central boiler demand

#### Scenario: Startup recount includes already-active underlyings
- **GIVEN** a participating thermostat whose underlying became active before its state change could be counted by the central boiler sensor
- **WHEN** all of the thermostat's underlyings finish initialization
- **THEN** the central boiler sensor recalculates from current participant states and includes the thermostat's eligible underlying count

#### Scenario: Each calling valve is counted
- **GIVEN** a participating direct-valve thermostat with positive calculated demand has two climate/valve pairs in `devices_calling_for_hvac`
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

#### Scenario: HVAC call changes while observed opening stays the same
- **GIVEN** a participating direct-valve thermostat in `heat` mode has positive calculated demand and an observed-active valve whose associated climate is `off`
- **WHEN** the associated climate changes to `heat` while the valve remains open
- **THEN** the central boiler count is recalculated from the updated HVAC calls even though the observed-active device count did not change

#### Scenario: Zero demand excludes a reported-open valve from both boiler thresholds
- **GIVEN** a participating direct-valve thermostat in `heat` mode has positive calculated demand and a reported-open valve paired with a climate in `heat` mode
- **WHEN** the calculated demand becomes zero while the valve opening and the previously reported mean cycle power remain unchanged
- **THEN** the thermostat's contributions to the boiler's active-device count and active power are recalculated to zero

#### Scenario: Returning demand recalculates both boiler contributions
- **GIVEN** a participating direct-valve thermostat in `heat` mode has zero calculated demand and a reported-open valve paired with a climate in `heat` mode
- **WHEN** its calculated demand becomes positive while the valve opening remains unchanged
- **THEN** the thermostat's active-device count and active power contributions are recalculated under the normal rules
