# Climate Control and Self-Regulation

## Purpose

Defines underlying climate control, PI setpoint self-regulation modes, device temperature offset compensation, send filtering, delayed setpoint resend on mode change, external temperature synchronization, and fan/swing/humidity forwarding for over-climate thermostats.

## Requirements

### Requirement: PI setpoint self-regulation in heat and cool modes
In `heat` and `cool` modes, a setpoint-regulated `over_climate` thermostat SHALL adjust the target setpoint sent to underlying climates using a PI regulator with proportional error, bounded accumulated integral error, overheat protection on sign reversal, and outdoor temperature offset, according to the configured mode (`None`, `Slow`, `Light`, `Medium`, `Strong`, or YAML `Expert`).

#### Scenario: Regulated setpoint computed in heating mode
- **GIVEN** an `over_climate` thermostat in `heat` mode with `Medium` self-regulation (`kp=0.3`, `ki=0.05`, `k_ext=0.1`, `offset_max=2`) where room temperature is below target
- **WHEN** regulated temperature calculation runs
- **THEN** the calculated setpoint adds the clamped proportional, integral, and outdoor terms to the target temperature and rounds to the regulation step

#### Scenario: Overheat protection halves accumulated error on sign reversal
- **GIVEN** an `over_climate` thermostat with positive accumulated error and `overheat_protection` enabled
- **WHEN** room temperature rises above target so that the current error becomes negative
- **THEN** the regulator attenuates the accumulated error before accumulating the new step

#### Scenario: Non-heat/cool active modes send raw target
- **GIVEN** an `over_climate` thermostat operating in an active non-heat/cool mode other than `fan_only` or `dry` (such as `auto`)
- **WHEN** temperature control runs
- **THEN** the thermostat sends the raw target temperature without applying PI self-regulation

#### Scenario: Fan-only and dry modes do not send target temperature
- **GIVEN** an `over_climate` thermostat or underlying climate in `fan_only` or `dry` mode
- **WHEN** temperature control runs or `set_temperature` is invoked on that underlying climate
- **THEN** no `climate.set_temperature` service call is sent to the underlying climate

### Requirement: Runtime self-regulation mode change
The `set_auto_regulation_mode` service SHALL switch the self-regulation mode of a setpoint-regulated `over_climate` thermostat at runtime, resetting accumulated integral error and immediately recalculating and sending the regulated setpoint.

#### Scenario: Switching self-regulation mode resets integral error
- **WHEN** `set_auto_regulation_mode` is called with `Strong` on an `over_climate` thermostat
- **THEN** the PI regulator is recreated with `Strong` parameters (`offset_max=5`), accumulated error resets to zero, and a new regulated setpoint is evaluated

### Requirement: Device temperature offset, clamping, and send filtering
When sending a regulated setpoint to each underlying climate, the thermostat SHALL optionally add the difference between the device internal temperature and room temperature, round and clamp to the underlying climate's step and min/max range, suppress sends below `auto_regulation_dtemp` unless forced, and throttle non-forced sends within `auto_regulation_period_min` with a 20-second retry.

#### Scenario: Device internal temperature compensation applied
- **GIVEN** an `over_climate` thermostat with `auto_regulation_use_device_temp` enabled where room temperature is 19.0 °C, regulated target is 20.5 °C, and the underlying climate reports 21.0 °C internally
- **WHEN** the setpoint is prepared for that underlying climate
- **THEN** a +2.0 °C device offset is added before rounding and clamping to the device's supported temperature range

#### Scenario: Setpoint change within period threshold deferred
- **GIVEN** an `over_climate` thermostat whose last regulated send occurred less than `auto_regulation_period_min` minutes ago
- **WHEN** a non-forced control cycle computes a changed regulated setpoint
- **THEN** the send is skipped and retried automatically after 20 seconds

### Requirement: Delayed setpoint resend after underlying mode change
Whenever an underlying climate's HVAC mode is switched to `heat` or `cool`, the thermostat SHALL cancel any prior resend timer and schedule a follow-up setpoint send 2 seconds later to ensure devices that reset their setpoint on mode transitions adopt the commanded temperature.

#### Scenario: Mode change to heat triggers follow-up setpoint send
- **WHEN** an `over_climate` thermostat commands an underlying climate to switch to `heat`
- **THEN** the thermostat schedules a follow-up `set_temperature` command 2 seconds later with the current regulated or target temperature

### Requirement: Internal device temperature synchronization
When internal device temperature synchronization is enabled, an `over_climate` thermostat SHALL update each mapped number entity on room temperature changes and at least every 30 minutes during control cycles, either as a computed calibration offset (when changed) or as the clamped room temperature directly (on every trigger).

#### Scenario: Calibration offset mode sends only when offset changes
- **GIVEN** an `over_climate` thermostat configured with `sync_device_internal_temp` and `sync_with_calibration` enabled
- **WHEN** room temperature changes and the computed calibration offset differs from the entity's current offset
- **THEN** the clamped offset rounded to the entity step is written to the calibration number entity

#### Scenario: Direct temperature mode refreshes periodically
- **GIVEN** an `over_climate` thermostat configured with `sync_device_internal_temp` enabled and `sync_with_calibration` disabled
- **WHEN** 30 minutes have elapsed since the last synchronization during a control cycle
- **THEN** the clamped room temperature is re-sent to each synchronization number entity

### Requirement: Fan, swing, humidity, and action forwarding
An `over_climate` thermostat SHALL mirror supported features, fan modes, swing modes, and auxiliary heat capabilities from its first underlying climate, forward fan/swing/humidity/aux-heat commands to all underlying climates (throttling fan commands within 2 seconds of a prior command), and derive `hvac_action` across all underlyings with fallback simulation when a device omits `hvac_action`.

#### Scenario: Fan command propagated to all underlying climates
- **GIVEN** an `over_climate` thermostat controlling two underlying climate entities
- **WHEN** a user sets `fan_mode` to `high`
- **THEN** both underlying climate entities receive the `set_fan_mode` command for `high`

#### Scenario: Simulated HVAC action when underlying omits hvac_action
- **GIVEN** an underlying climate in `heat` mode whose state omits `hvac_action` while its target temperature exceeds its current temperature
- **WHEN** the thermostat computes its effective `hvac_action`
- **THEN** the thermostat reports `heating`
