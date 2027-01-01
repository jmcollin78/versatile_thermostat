## MODIFIED Requirements

### Requirement: Manual target temperature change
Setting a manual target temperature SHALL update the requested temperature, switch to `"none"` preset or start a timed manual override when `manual_override_duration_min` is positive and a non-`"none"` or timed preset was active, and optionally update the requested HVAC mode after validation. If window turn-off admission blocks the requested start, the thermostat SHALL discard the combined command before changing the temperature or preset.

#### Scenario: Manual temperature change with override duration configured
- **GIVEN** a thermostat in `comfort` preset with `manual_override_duration_min` set to 60
- **WHEN** the user sets a manual target temperature
- **THEN** the thermostat applies the manual temperature as a 60-minute timed override and reverts to `comfort` on expiry

#### Scenario: Manual temperature change without override duration
- **GIVEN** a thermostat in `comfort` preset with `manual_override_duration_min` set to 0
- **WHEN** the user sets a manual target temperature
- **THEN** the requested preset switches permanently to `none` with the new target temperature

#### Scenario: A blocked start leaves the manual target and preset untouched
- **GIVEN** the thermostat requests off and blocks direct starts during active window turn-off
- **WHEN** a direct temperature command includes an active HVAC mode
- **THEN** the mode, target and preset requests are left intact
