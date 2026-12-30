## ADDED Requirements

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
