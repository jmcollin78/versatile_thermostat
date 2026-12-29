## ADDED Requirements

### Requirement: Per-device setpoint diagnostics
An `over_climate` thermostat SHALL expose each underlying climate's setpoint reference at `vtherm_over_climate.underlying_temperature_tracking.underlyings[entity_id].last_sent_temperature` without issuing device commands.

#### Scenario: Devices have different temperature steps
- **WHEN** the thermostat publishes attributes after applying different device steps
- **THEN** each entry contains its own normalized setpoint, which may differ from the room target

#### Scenario: No setpoint reference
- **WHEN** a configured climate has no setpoint reference
- **THEN** its entry contains a null value
