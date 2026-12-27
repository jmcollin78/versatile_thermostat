# Spec Delta

## MODIFIED Requirements

### Requirement: Centralized control mode across opted-in thermostats
The central configuration SHALL expose a `central_mode` select entity (restored across restarts, defaulting to `Auto`) offering `Auto`, `Stopped`, `Heat only`, `Cool only`, and `Frost protection`, and SHALL propagate changes to every thermostat with `use_central_mode` enabled while leaving opted-out thermostats unaffected.

#### Scenario: Central mode Stopped turns off opted-in thermostats only
- **GIVEN** Thermostat A with `use_central_mode: true` and Thermostat B with `use_central_mode: false`, both heating
- **WHEN** `central_mode` is set to `Stopped`
- **THEN** Thermostat A's effective HVAC mode becomes `off` with reason `hvac_off_central_mode`, while Thermostat B continues heating

#### Scenario: Central mode Frost protection forces heat and frost preset
- **GIVEN** an opted-in heating thermostat supporting `frost` preset whose requested mode is `heat`
- **WHEN** `central_mode` is set to `Frost protection`
- **THEN** the thermostat switches to `heat` with effective preset `frost` and ignores requests for other presets
- **AND** an opted-in thermostat without `frost` preset or `heat` support is forced to `off`

#### Scenario: Selector accepts a mode immediately
- **GIVEN** one or more opted-in thermostats whose propagation is still pending
- **WHEN** a valid central mode is selected
- **THEN** the selector publishes the selected mode without waiting for every VTherm propagation to complete

#### Scenario: VTherms receive a central mode change concurrently
- **GIVEN** several opted-in VTherms
- **WHEN** the central mode changes
- **THEN** their state updates SHALL be started concurrently rather than one after another

#### Scenario: A newer request supersedes an unfinished request
- **GIVEN** a central mode propagation for `Frost protection` is still running
- **WHEN** `Auto` is selected before the first propagation completes
- **THEN** `Auto` SHALL remain the latest requested mode
- **AND** the VTherms SHALL ultimately be propagated with `Auto`
- **AND** the new request SHALL NOT be rejected or discarded

#### Scenario: Stale propagation cannot become final
- **GIVEN** multiple central mode propagation generations overlap
- **WHEN** an older propagation completes after a newer propagation
- **THEN** the older completion SHALL NOT leave any opted-in VTherm at the older mode
- **AND** the latest requested mode SHALL be applied again if necessary

#### Scenario: One VTherm failure does not stop other notifications
- **GIVEN** several opted-in VTherms
- **WHEN** one VTherm fails while applying a central mode
- **THEN** notification SHALL continue for the remaining VTherms
