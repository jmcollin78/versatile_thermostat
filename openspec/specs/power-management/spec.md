# Power Management

## Purpose

Defines central electrical power monitoring, unit normalization across watts and kilowatts, temperature-gap prioritized load shedding and unshedding, pre-activation budget checks with temporary reservations, and overpowering state notifications.

## Requirements

### Requirement: Power measurement and unit normalization
Central power management SHALL monitor configured `power_sensor_entity_id` and `max_power_sensor_entity_id`, normalize all power measurements, device ratings, and thresholds internally to watts (`kW * 1000`, with central `auto` mode inferring unit from each sensor's `unit_of_measurement` and defaulting to watts), and expose each thermostat's power and energy in its own configured unit (`w`/`Wh` or `kw`/`kWh`).

#### Scenario: Mixed kW central sensor and W thermostat rating
- **GIVEN** central power management in `auto` mode reading a `kW` total power sensor (`4.5 kW`) and `kW` max power sensor (`6.0 kW`), and a thermostat rated at `2000 W`
- **WHEN** available power budget is calculated
- **THEN** the manager evaluates `6000 W - 4500 W = 1500 W` available against the thermostat's `2000 W` load

### Requirement: Debounced temperature-gap prioritized load shedding
Whenever central power or max power sensors update, the central power manager SHALL coalesce shedding evaluation behind a 20-second debounce timer, clear temporary startup reservations on new current-power readings, and when current power exceeds max power, shed active thermostats in ascending order of `target - current_temperature` until the deficit is recovered. A valve thermostat in `VThermHvacMode_SLEEP` SHALL NOT be shed or contribute to the estimated power gain.

#### Scenario: Room closest to setpoint is shed first
- **GIVEN** total power exceeds max power by 1000 W with Room A active at 19.8 °C (target 20.0 °C, 1500 W) and Room B active at 17.0 °C (target 20.0 °C, 1500 W)
- **WHEN** load shedding runs after the 20-second debounce
- **THEN** Room A is placed in overpowering state and turned off, satisfying the 1000 W deficit, while Room B continues heating

#### Scenario: Open sleeping valve does not provide a shedding gain
- **GIVEN** power exceeds the configured maximum and a power-managed direct-valve thermostat is in `VThermHvacMode_SLEEP` with a reported-open valve
- **WHEN** load shedding is evaluated
- **THEN** the thermostat is not shed and contributes no estimated power gain, even though its `is_device_active` is true

#### Scenario: Configured direct-valve thermostat can be shed while heating
- **GIVEN** power exceeds the configured maximum and a power-managed direct-valve thermostat in `VThermHvacMode_HEAT` has a reported-open valve
- **WHEN** load shedding selects the thermostat under the existing priority rules
- **THEN** the thermostat is shed and its configured device power is counted as estimated gain

### Requirement: Prioritized unshedding when power budget returns
When available power is non-negative, the central power manager SHALL restore shed thermostats in descending order of `target - current_temperature` (furthest from target first), checking estimated consumption (`max(device_power / nb_underlyings, device_power * on_percent)`) against remaining budget before clearing each thermostat's overpowering state.

#### Scenario: Room furthest from setpoint is unshed first
- **GIVEN** Room A (gap 0.5 °C, 1500 W) and Room B (gap 3.0 °C, 1500 W) are both shed and 2000 W of power budget becomes available
- **WHEN** unshedding runs
- **THEN** Room B exits overpowering state first while Room A remains shed until sufficient budget is free

### Requirement: Pre-activation power check
Before activating an underlying switch or setting an underlying climate to `heat` or `cool`, a power-managed thermostat SHALL check current power, pending startup reservations, and startup power against `max_power`. If the budget would be exceeded, activation SHALL be refused and overpowering SHALL begin without changing the requested HVAC mode.

#### Scenario: Underlying activation refused when budget exceeded
- **GIVEN** a power-managed over-switch thermostat whose `device_power` would push current power plus active reservations above `max_power`
- **WHEN** the cycle scheduler attempts to turn on an underlying switch
- **THEN** the turn-on is refused, overpowering state becomes `on`, active underlyings are turned off, the effective preset switches to `power`, and `versatile_thermostat_power_event` (`type: start`) is fired

#### Scenario: Startup reservation counts only marginal relay power
- **GIVEN** a power-managed over-switch thermostat with three underlying switches and `device_power` of `750 W`, where two switches are known to be active
- **WHEN** startup power is checked for each identified underlying
- **THEN** each known-active switch contributes `0 W` of marginal startup power and a switch not known to be active contributes `250 W`

### Requirement: Overpowering behavior and recovery
On refusal, the thermostat SHALL apply the `power` preset and `power_temp`, turn off active underlyings, and fire `versatile_thermostat_power_event`. It SHALL skip redundant `set_temperature` calls to climate underlyings that remain `off` and restart them when overpowering ends. Overpowering SHALL clear only when the power budget returns or the requested HVAC mode becomes `off` or `sleep`. A climate-mode command needed to enter `VThermHvacMode_SLEEP` SHALL bypass the power check.

#### Scenario: Turning thermostat off via requested mode clears overpowering state
- **GIVEN** a thermostat currently in overpowering state
- **WHEN** the thermostat's requested HVAC mode becomes `off` or `sleep`
- **THEN** its overpowering state is cleared

#### Scenario: Temporary feature override off does not clear overpowering state
- **GIVEN** a thermostat requested to heat and currently in overpowering state
- **WHEN** a temporary feature override forces the effective HVAC mode to `off` while the requested HVAC mode remains `heat`
- **THEN** overpowering state stays active until power budget returns or the requested HVAC mode becomes `off` or `sleep`

#### Scenario: Power budget does not prevent entry into sleep
- **GIVEN** a power-managed direct-valve thermostat needs to command its underlying climate to `VThermHvacMode_HEAT` or `VThermHvacMode_COOL` to enter sleep
- **AND** the configured electrical power budget would otherwise refuse that command
- **WHEN** the thermostat requests entry into `VThermHvacMode_SLEEP`
- **THEN** the command is not refused by the pre-activation power check
