# Spec Delta

## MODIFIED Requirements

### Requirement: Delayed setpoint resend after underlying mode change
Whenever an underlying climate's HVAC mode is switched to `heat` or `cool`, the thermostat SHALL cancel any prior check timer and schedule a check 2 seconds later. The check SHALL send the setpoint only when the device is not in the expected mode, reports no setpoint, or reports a setpoint different from the one to send, so that devices that reset or ignore their setpoint on mode transitions adopt the commanded temperature without being commanded twice when they already hold it. The check SHALL do nothing for an unavailable device.

#### Scenario: Mode change to heat triggers follow-up setpoint send
- **GIVEN** an `over_climate` thermostat that commanded an underlying climate to switch to `heat` with a setpoint of 21 °C
- **WHEN** the check runs 2 seconds later and the underlying reports a setpoint of 18 °C
- **THEN** the thermostat sends a `set_temperature` command with the current regulated or target temperature

#### Scenario: Setpoint already reported is not sent again
- **GIVEN** an `over_climate` thermostat that commanded an underlying climate to switch to `heat` with a setpoint of 21 °C
- **WHEN** the check runs 2 seconds later, the underlying is in `heat` and reports a setpoint of 21 °C
- **THEN** no climate command is sent and the plugins are told the setpoint was already in place

#### Scenario: Setpoint not reported is sent
- **GIVEN** an `over_climate` thermostat whose underlying climate reports no target temperature
- **WHEN** the check runs 2 seconds after a switch to `heat`
- **THEN** the thermostat sends a `set_temperature` command

#### Scenario: Both bounds of a range device are compared
- **GIVEN** an underlying climate that supports a target temperature range and reports a low bound of 21 °C and a high bound of 23 °C
- **WHEN** the check runs for a setpoint of 21 °C
- **THEN** the thermostat sends a `set_temperature` command, because the high bound differs from the setpoint

#### Scenario: Setpoint rounded by the device step is compared after rounding
- **GIVEN** an underlying climate with a target temperature step of 0.5 that reports 23.5 °C after the thermostat commanded 23.3 °C
- **WHEN** the check runs
- **THEN** the setpoint to send is 23.5 °C, equal to the reported one, and no climate command is sent

#### Scenario: Setpoint not adopted by a lazy device is sent
- **GIVEN** an underlying climate that kept its previous setpoint after the thermostat commanded a new one
- **WHEN** the check runs 2 seconds later
- **THEN** the thermostat sends a `set_temperature` command

#### Scenario: Device in the wrong mode receives the mode then the setpoint
- **GIVEN** an `over_climate` thermostat expecting `heat` whose underlying reports `off` when the check runs, with a reported setpoint equal to the one to send
- **WHEN** the check runs
- **THEN** the thermostat sends `set_hvac_mode` then `set_temperature`, both awaited, in that order

#### Scenario: Unavailable device is left alone
- **GIVEN** an underlying climate that is unavailable or unknown when the check runs
- **WHEN** the check runs
- **THEN** no climate command is sent

#### Scenario: Mode still pending leaves with the setpoint
- **GIVEN** an `over_climate` thermostat whose heat or cool decision has not been sent yet when the check runs, and whose underlying reports the setpoint to send
- **WHEN** the check runs
- **THEN** the thermostat sends a `set_temperature` command that carries the mode
