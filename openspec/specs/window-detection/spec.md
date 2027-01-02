# Window Detection

## Purpose

Defines open window detection via binary sensors or automatic EMA temperature-slope analysis, configurable response actions, bypass controls, events, and binary sensor reporting.

## Requirements

### Requirement: Sensor-based open window detection with delays
When configured with a window binary sensor, the thermostat SHALL apply `window_delay` before entering open-window state and `window_off_delay` (defaulting to `window_delay`) before leaving it. If an open-window state was previously detected and the sensor is closed at startup after a Home Assistant restart, the thermostat SHALL keep the open-window state until a full `window_off_delay` has elapsed since the sensor first reports an available `off` state. Pending timers SHALL be cancelled whenever the sensor state changes or becomes unavailable.

#### Scenario: Window opens and remains open past open delay
- **GIVEN** a thermostat with a window sensor and `window_delay` set to 30 seconds
- **WHEN** the window sensor transitions to `on` and stays `on` for 30 seconds
- **THEN** the thermostat detects an open window and applies the configured window action

#### Scenario: Brief window opening cancelled before delay elapses
- **GIVEN** a thermostat with `window_delay` set to 30 seconds
- **WHEN** the window sensor turns `on` and returns to `off` after 10 seconds
- **THEN** the pending timer is cancelled and no open-window action is triggered

#### Scenario: Pending window-off delay restarts after Home Assistant restart
- **GIVEN** a thermostat with a detected open window and a pending `window_off_delay`
- **WHEN** Home Assistant restarts and the window sensor reports an available `off` state
- **THEN** the thermostat keeps the open-window state until the full configured `window_off_delay` has elapsed since that `off` state became available

### Requirement: Automatic window detection via EMA temperature slope
Without a window sensor and with positive `window_auto_open_threshold` and `window_auto_max_duration`, the thermostat SHALL smooth EMA slope (`0.2 * previous + 0.8 * current`, ignoring spikes above 120 °C/h, requiring at least 4 samples), trigger an open window below `-window_auto_open_threshold` while active (with positive `on_percent` on proportional types), and end it at `window_auto_close_threshold` or max duration expiry.

#### Scenario: Steep temperature drop triggers automatic open window
- **GIVEN** an active heating thermostat with automatic window detection (`window_auto_open_threshold=3.0` °C/h, `window_auto_max_duration=30` min) and at least 4 EMA samples
- **WHEN** the smoothed temperature slope drops to `-4.0` °C/h
- **THEN** automatic open-window detection activates, starts the 30-minute maximum duration timer, and fires `versatile_thermostat_window_auto_event` with `type: start` and `cause: slope alert`

#### Scenario: Automatic open window ends on max duration expiry
- **GIVEN** an active automatic open-window alert with `window_auto_max_duration` set to 30 minutes
- **WHEN** 30 minutes elapse without the slope recovering above `window_auto_close_threshold`
- **THEN** automatic open-window detection ends and fires `versatile_thermostat_window_auto_event` with `type: end` and `cause: max duration expiration`

### Requirement: Window response actions
When an open window is detected and bypass is off, the thermostat SHALL execute the configured `window_action`: force `off` (`window_turn_off`), force `fan_only` with fallback to `off` if unsupported (`window_fan_only`), or keep the requested HVAC mode while overriding the target temperature to `eco` (`window_eco_temp`) or `frost` (`window_frost_temp`, falling back to `eco` when cooling).

#### Scenario: Turn-off window action stops heating
- **GIVEN** a heating thermostat with `window_action` set to `window_turn_off`
- **WHEN** an open window is detected
- **THEN** the effective HVAC mode becomes `off` with off reason `hvac_off_window_detection`

#### Scenario: Eco temperature action preserves HVAC mode and preset
- **GIVEN** a heating thermostat in `comfort` preset with `window_action` set to `window_eco_temp`
- **WHEN** an open window is detected
- **THEN** the thermostat remains in `heat` mode and `comfort` preset while applying the `eco` preset target temperature

### Requirement: Window bypass service and binary sensors
The `set_window_bypass` service SHALL toggle and persist bypass state across restarts, suppressing open-window actions while active, whereas the window binary sensor SHALL continue reflecting the raw sensor or automatic open-window state alongside a dedicated bypass binary sensor.

#### Scenario: Bypass suppresses action while keeping raw window binary sensor on
- **GIVEN** a thermostat with an open window detected
- **WHEN** `set_window_bypass` is called with `window_bypass: true`
- **THEN** the thermostat resumes normal operation, the bypass binary sensor reports `on`, and the window binary sensor continues reporting `on` while the window remains open
