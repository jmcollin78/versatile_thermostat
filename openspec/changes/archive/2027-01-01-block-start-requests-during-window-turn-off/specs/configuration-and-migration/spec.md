## MODIFIED Requirements

### Requirement: Menu-driven config and options flows
The integration SHALL provide a menu-driven flow for creating and updating entries where the thermostat type is chosen only at creation, feature steps appear dynamically according to enabled features, and finalization is blocked until all mandatory parameters for the chosen type are present.

#### Scenario: Single central configuration enforced
- **GIVEN** an enabled central configuration entry already exists
- **WHEN** a user starts creating a new Versatile Thermostat config entry
- **THEN** the `thermostat_central_config` option is omitted from the thermostat type selector

#### Scenario: Incomplete configuration cannot be finalized
- **GIVEN** a new `over_switch` entry whose underlying switch entities have not been configured
- **WHEN** the user views the configuration menu
- **THEN** the menu displays the incomplete-configuration item instead of finalize and prevents saving

#### Scenario: Disabling a feature cleans stale keys on finalize
- **GIVEN** a thermostat previously configured with window detection where the user disables the window feature
- **WHEN** the user finalizes the options flow
- **THEN** window sensor, threshold, start-blocking setting, and central-config inheritance keys for that feature are removed from saved entry data

### Requirement: Central configuration inheritance
When a thermostat enables central configuration inheritance for a parameter group, runtime configuration SHALL inherit that group's values from the central configuration entry while retaining explicitly local settings such as the per-thermostat power display unit.

#### Scenario: Inherited group ignores stale local values
- **GIVEN** a thermostat with `use_tpi_central_config` enabled and a central configuration defining TPI coefficients
- **WHEN** the thermostat initializes its merged configuration
- **THEN** the central TPI coefficients are used even if old local TPI values existed in the entry

#### Scenario: Per-thermostat power unit remains local
- **GIVEN** a thermostat with `use_power_central_config` enabled and its own `power_unit` set to `w` while central configuration uses `auto`
- **WHEN** the thermostat initializes its merged configuration
- **THEN** the thermostat inherits central power sensors while preserving its local `w` power unit

#### Scenario: Central inheritance rejected without central entry
- **GIVEN** no central configuration entry exists
- **WHEN** a user enables a central inheritance flag or central boiler participation
- **THEN** the form rejects the submission with error `no_central_config`

#### Scenario: Window start blocking follows the chosen configuration
- **GIVEN** central Window settings enable discarding starts during window turn-off
- **WHEN** a thermostat inherits those settings
- **THEN** it uses the central value even if its entry contains a stale local value
- **AND** a thermostat using local Window settings retains its local choice
