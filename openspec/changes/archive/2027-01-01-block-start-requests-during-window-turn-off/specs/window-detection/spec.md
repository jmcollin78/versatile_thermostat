## ADDED Requirements

### Requirement: Optional rejection of direct starts during window turn-off

The thermostat SHALL provide a local or inherited setting, disabled by
default, to discard a direct request to change the requested HVAC mode from
off to an active mode while processed window detection is enforcing the
turn-off action. A discarded request SHALL leave the existing request intact.
A combined setpoint and start command SHALL be discarded as one request.

#### Scenario: Direct request stays off after the closing delay

- **GIVEN** the option is enabled, the thermostat requests off, and window turn-off is active
- **WHEN** a direct climate command requests an active mode, including during the closing delay
- **THEN** the requested mode stays off
- **AND** ending window protection does not start the thermostat

#### Scenario: An existing active request resumes

- **GIVEN** the thermostat requested an active mode before the window opened
- **WHEN** window protection ends with that request still in place
- **THEN** the thermostat restores the requested mode

#### Scenario: An explicit off can cancel a request

- **GIVEN** window protection is holding the effective mode off over an active request
- **WHEN** a direct command requests off
- **THEN** the requested mode becomes off

#### Scenario: A combined start and setpoint is discarded

- **GIVEN** the option is enabled and window turn-off is holding the thermostat off
- **WHEN** one direct temperature command requests a setpoint and starts the off thermostat
- **THEN** the mode and setpoint requests are discarded together

#### Scenario: Usual admission applies outside the gate

- **GIVEN** the option is disabled, window bypass is enabled, or the window turn-off action is inactive
- **WHEN** a direct command requests an active mode
- **THEN** the thermostat handles the request normally

#### Scenario: Temperature-only requests retain their usual behavior

- **GIVEN** the option is enabled and window turn-off is active
- **WHEN** a direct command sets a temperature without requesting an HVAC mode
- **THEN** the thermostat handles the temperature request normally
