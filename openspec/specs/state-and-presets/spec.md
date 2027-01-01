# State and Presets

## Purpose

Defines requested versus effective thermostat state resolution, override priority order across HVAC modes, presets, and target temperatures, preset availability rules, and manual target changes.

## Requirements

### Requirement: Separation of requested and effective state
A thermostat SHALL maintain a requested state capturing user or external intent separately from an effective state computed from active overrides, so that ending an override restores the requested intent.

#### Scenario: Override ends and restores intent
- **GIVEN** a thermostat requested to heat in `comfort` preset is forced off by an open window
- **WHEN** the window closes and the off delay elapses
- **THEN** the effective state returns to heating in `comfort` preset without requiring a new user command

### Requirement: Effective HVAC mode priority order
When resolving the effective HVAC mode, the thermostat SHALL apply overrides in strict priority order: inhibition, central mode `Stopped`, safety off (climate thermostats or proportional thermostats with zero default power), open window mode action, external auto-start/stop stop mode, central mode `Cool only` / `Heat only` / `Frost protection`, and finally the requested HVAC mode.

#### Scenario: Inhibition overrides all other modes
- **GIVEN** a thermostat requested to heat with an active window or central mode
- **WHEN** inhibition is active
- **THEN** the effective HVAC mode is `off` with off reason `hvac_off_inhibition`

#### Scenario: Proportional safety with non-zero default power stays on
- **GIVEN** a proportional thermostat in safety mode with a configured default power greater than zero
- **WHEN** the effective HVAC mode is calculated
- **THEN** the thermostat remains in its requested heating or cooling mode instead of turning off

#### Scenario: Overpowering does not alter HVAC mode
- **GIVEN** a thermostat requested to heat while overpowering load shedding is active
- **WHEN** the effective HVAC mode is calculated
- **THEN** the effective HVAC mode remains `heat` while the preset switches to `power`, and external auto-start/stop detection is suspended and ignored until overpowering ends

#### Scenario: Hidden preset overrides do not reset auto-start/stop delay
- **GIVEN** a thermostat with an external auto-start/stop manager
- **WHEN** overpowering or safety switches the effective preset to or from a hidden preset (`power` or `safety`)
- **THEN** the auto-start/stop switch delay is not reset

#### Scenario: Unsupported central or window mode falls back to off
- **GIVEN** a heat-only thermostat with central mode set to `Cool only` or window action set to `fan_only`
- **WHEN** the effective HVAC mode is calculated
- **THEN** the effective HVAC mode becomes `off` with the corresponding off reason

### Requirement: Effective preset priority order
When the effective HVAC mode is not `off`, the thermostat SHALL resolve the effective preset in strict priority order: overpowering (`power`), safety (`safety`), central `Frost protection` (`frost` in heat mode), active timed preset or manual override, and finally the requested preset.

#### Scenario: Overpowering overrides safety and timed presets
- **GIVEN** a heating thermostat with both safety mode and overpowering active
- **WHEN** the effective preset is calculated
- **THEN** the effective preset becomes `power`

#### Scenario: Hidden presets cannot become requested presets
- **WHEN** the thermostat exposes available preset modes or restores requested state
- **THEN** the hidden presets `power` and `safety` are excluded from the visible preset list and are never promoted into requested state

### Requirement: Effective target temperature priority order
The thermostat SHALL resolve the effective target temperature in strict priority order: open window temperature action (`frost` or `eco`, falling back from `frost` to `eco` when cooling), motion-based `activity` preset, presence absence away temperature, and finally the temperature of the effective preset or requested manual target.

#### Scenario: Window frost action while cooling falls back to eco
- **GIVEN** a cooling thermostat with window detection configured to apply the `frost` preset temperature
- **WHEN** an open window is detected
- **THEN** the effective target temperature uses the `eco` cooling preset temperature

#### Scenario: Absence applies away temperature only for enabled presets
- **GIVEN** a thermostat with presence detection reporting absence and an active preset whose base temperature is greater than zero
- **WHEN** the target temperature is resolved
- **THEN** the corresponding `_away` preset temperature is selected
- **AND** if the base preset temperature is zero, the preset remains disabled

### Requirement: Preset visibility and AC mode resolution
A thermostat SHALL expose `"none"`, each of `frost`, `eco`, `comfort`, and `boost` whose configured temperature is strictly positive, and `"activity"` when motion detection is configured; AC-specific `_ac` temperatures SHALL be used in cooling mode, and `frost` SHALL be removed on cool-only climate devices.

#### Scenario: Cool-only climate removes frost preset
- **GIVEN** an `over_climate` thermostat with AC mode enabled whose underlying climate does not support `heat`
- **WHEN** underlying initialization completes
- **THEN** `frost` is omitted from the thermostat's available preset modes

#### Scenario: AC preset temperature selection while temporarily off
- **GIVEN** an AC-enabled thermostat whose requested mode is `cool` and whose effective mode is `off` or `fan_only`
- **WHEN** a preset temperature is looked up
- **THEN** the `_ac` temperature variant for that preset is returned

### Requirement: Preset selection validation and central mode guard
Setting a preset mode SHALL reject unknown presets with an error before altering active overrides, and SHALL ignore preset changes forbidden by central `Frost protection` mode.

#### Scenario: Unknown preset rejected
- **WHEN** a user or automation requests a preset mode not in the thermostat's supported presets
- **THEN** the request raises a validation error and any active manual override remains intact

#### Scenario: Non-frost preset ignored during central frost protection
- **GIVEN** a thermostat controlled by central mode `Frost protection`
- **WHEN** a user requests the `comfort` preset
- **THEN** the preset request is ignored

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

### Requirement: Supported HVAC modes and off reasons
Each thermostat type SHALL advertise only its supported HVAC modes, map internal `sleep` mode to `off` for legacy Home Assistant state representation, and publish the active off reason in diagnostic state messages.

#### Scenario: Over-climate with valve regulation in AC mode
- **WHEN** an `over_climate` thermostat with direct valve regulation is configured with AC mode enabled
- **THEN** its supported HVAC modes are `cool`, `sleep`, and `off`

#### Scenario: Manual turn-off records off reason
- **WHEN** a user sets a thermostat's HVAC mode to `off` with no overriding feature active
- **THEN** the thermostat records off reason `hvac_off_manual` and includes it in state messages
