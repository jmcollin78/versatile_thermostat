# TPI Regulation

## Purpose

Defines the built-in Time Proportional and Integral (TPI) proportional demand calculation, hysteresis cut-off thresholds, missing-sensor handling, runtime parameter updates, and pluggable proportional algorithm selection.

## Requirements

### Requirement: TPI power percentage formula
For proportional thermostats using the built-in TPI algorithm while active (`heat` or `cool`), the algorithm SHALL calculate `on_percent = clamp(coef_int * delta_int + coef_ext * delta_ext, 0.0, 1.0)`, capped by global `max_on_percent` and rounded to 2 decimal places, inverting temperature deltas in `cool` mode and treating a missing outdoor temperature as zero external delta.

#### Scenario: Heating TPI calculation with indoor and outdoor sensors
- **GIVEN** a TPI thermostat in `heat` mode with `tpi_coef_int=0.6`, `tpi_coef_ext=0.01`, target 20.0 °C, room 19.0 °C, outdoor 10.0 °C, and no `max_on_percent` cap
- **WHEN** demand is calculated
- **THEN** `on_percent` equals `0.70` (`0.6 * 1.0 + 0.01 * 10.0`)

#### Scenario: Global max_on_percent caps calculated and safety power
- **GIVEN** `max_on_percent` is configured to `0.8` in `configuration.yaml`
- **WHEN** TPI calculates a demand of `0.95`
- **THEN** the effective `on_percent` is capped at `0.8`

#### Scenario: No outdoor temperature sensor disables external coefficient
- **GIVEN** a TPI thermostat with no outdoor temperature sensor configured
- **WHEN** TPI initializes
- **THEN** `tpi_coef_ext` is forced to `0` and demand depends only on the indoor temperature delta

### Requirement: Hysteresis overshoot thresholds
When both `tpi_threshold_low` and `tpi_threshold_high` are non-zero, the TPI algorithm SHALL cut output to `0.0` once temperature overshoot exceeds `tpi_threshold_high` and keep output cut until overshoot falls below `tpi_threshold_low`, resetting the cut-off state on HVAC mode changes.

#### Scenario: Overshoot activates and retains hysteresis cut-off
- **GIVEN** a heating TPI thermostat with `tpi_threshold_low=0.1` and `tpi_threshold_high=0.5`
- **WHEN** room temperature rises 0.6 °C above target and then drops to 0.2 °C above target
- **THEN** `on_percent` is forced to `0.0` at +0.6 °C overshoot and remains `0.0` at +0.2 °C until overshoot drops below 0.1 °C

#### Scenario: Zero threshold disables hysteresis
- **GIVEN** a TPI thermostat where either `tpi_threshold_low` or `tpi_threshold_high` is `0`
- **WHEN** TPI initializes or updates parameters
- **THEN** both thresholds are treated as disabled (`0`) and no hysteresis cut-off is applied

### Requirement: Unavailable room or target temperature handling
When room temperature or target temperature is unavailable outside safety mode, the TPI algorithm SHALL report `on_percent` as `None` and the control cycle SHALL leave current switch states unchanged rather than forcing switches off or on.

#### Scenario: Missing room temperature preserves current switch state
- **GIVEN** a TPI over-switch thermostat not in safety mode whose room temperature sensor becomes `unavailable`
- **WHEN** a control cycle runs
- **THEN** `on_percent` is `None` and the thermostat skips modifying the underlying switch state

### Requirement: Runtime TPI parameter updates
The `set_tpi_parameters` service SHALL update `tpi_coef_int`, `tpi_coef_ext`, `minimal_activation_delay`, `minimal_deactivation_delay`, `tpi_threshold_low`, and `tpi_threshold_high` on a non-central TPI thermostat without reloading the config entry, rejecting calls when the thermostat uses central TPI configuration or a non-TPI algorithm.

#### Scenario: Successful TPI parameter update without reload
- **GIVEN** an unlocked TPI thermostat with local TPI configuration
- **WHEN** `set_tpi_parameters` is called with updated `tpi_coef_int` and `tpi_threshold_high`
- **THEN** the new parameters take effect immediately, are persisted to the config entry without reloading, and notify Auto TPI of the new reference coefficients

#### Scenario: Update rejected when inheriting central TPI configuration
- **GIVEN** a TPI thermostat with `use_tpi_central_config` enabled
- **WHEN** `set_tpi_parameters` is called
- **THEN** the service raises a validation error

### Requirement: Pluggable proportional algorithm selection
A proportional thermostat SHALL allow selecting any proportional algorithm registered by an external plugin in addition to built-in `tpi`, deferring lookup until startup if the plugin registers late and raising an error if still missing at startup.

#### Scenario: Late-registered plugin algorithm resolved at startup
- **GIVEN** a proportional thermostat configured to use a plugin algorithm that registers after config entry setup but before thermostat startup
- **WHEN** thermostat startup runs
- **THEN** the plugin algorithm handler is created, initialized, and bound to the cycle scheduler
