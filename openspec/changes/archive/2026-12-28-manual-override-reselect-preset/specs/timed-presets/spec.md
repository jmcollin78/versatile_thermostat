## ADDED Requirements

### Requirement: Preset selection during a manual override
When the user selects a supported preset during a manual override, the thermostat SHALL apply the selected preset and its temperature, even if that preset is the same as the desired preset.

#### Scenario: Reselecting the desired preset cancels manual override
- **GIVEN** a heating thermostat in `comfort` at 19 °C with `manual_override_duration_min=60`, where the user set a manual target temperature of 23 °C
- **WHEN** the user selects the `comfort` preset during the override
- **THEN** the manual override ends with `cause: "preset_selected"` and the thermostat applies `comfort` at 19 °C
