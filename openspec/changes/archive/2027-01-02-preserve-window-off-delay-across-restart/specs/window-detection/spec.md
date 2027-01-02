# Spec Delta

## MODIFIED Requirements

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
