## ADDED Requirements

### Requirement: Bounded mode repair of an underlying that falls back to off
When `repair_incorrect_state` is enabled and an underlying climate reports `off` while `heat` or `cool` is expected, the thermostat SHALL repair the mode at most 3 times, then log a single warning and stop. The count restarts on a new `heat` or `cool` command from the thermostat, or when the last repair is more than 5 minutes old.

#### Scenario: Device that falls back to off after each repair
- **GIVEN** an `over_climate` thermostat expecting `heat` with `repair_incorrect_state` enabled, whose underlying returns to `heat` after each repair and reports `off` again one second later
- **WHEN** the underlying has reported `off` after 3 repairs sent within 5 minutes of each other
- **THEN** no further mode command is sent and a single warning is logged

#### Scenario: Isolated off after a long stable period
- **GIVEN** an `over_climate` thermostat expecting `heat` whose last mode repair was sent more than 5 minutes ago
- **WHEN** the underlying reports `off`
- **THEN** the thermostat repairs the mode, even if 3 repairs were already sent before that period

#### Scenario: New command from the thermostat restarts the count
- **GIVEN** an `over_climate` thermostat that stopped repairing after 3 repairs
- **WHEN** the thermostat sends a new `heat` or `cool` command to the underlying
- **THEN** a later `off` report is repaired again
