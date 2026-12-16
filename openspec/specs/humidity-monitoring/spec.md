# Humidity Monitoring

## Purpose

Defines optional room humidity reporting via an explicit humidity sensor or automatic discovery on the room temperature sensor's device, startup retry handling, and fallback to underlying climate humidity.

## Requirements

### Requirement: Humidity sensor resolution priority
A thermostat SHALL disable external humidity monitoring when `use_humidity_feature` is explicitly `false`, bind to `humidity_sensor_entity_id` (`humidity_source: explicit`) when provided, or otherwise auto-detect the first `sensor` entity with `device_class: humidity` sharing the room temperature sensor's Home Assistant device (`humidity_source: auto`), without creating any new entities or altering thermal regulation.

#### Scenario: Auto-detection selects humidity sensor on the same device
- **GIVEN** a thermostat with `use_humidity_feature` enabled (or legacy unset), no explicit `humidity_sensor_entity_id`, and a room temperature sensor belonging to a multi-sensor device that also exposes a humidity sensor
- **WHEN** the thermostat initializes humidity monitoring
- **THEN** `humidity_source` is `auto` and `current_humidity` tracks that humidity sensor

#### Scenario: Explicit feature disable prevents auto-detection
- **GIVEN** a thermostat with `use_humidity_feature: false` whose room temperature device also exposes a humidity sensor
- **WHEN** the thermostat initializes
- **THEN** `humidity_source` is `none` and the external humidity sensor is ignored

### Requirement: Startup discovery retries and invalid-state handling
When humidity monitoring is not explicitly disabled and no sensor is found at startup, the thermostat SHALL retry discovery up to 3 times at 30-second intervals; invalid, `unknown`, `unavailable`, `NaN`, or infinite readings SHALL set `current_humidity` to `None` (logging once per invalid episode), and `over_climate` thermostats with `humidity_source: none` SHALL fall back to their first underlying climate's humidity.

#### Scenario: Delayed humidity sensor discovered on retry
- **GIVEN** a thermostat with auto humidity detection whose companion humidity sensor registers 20 seconds after thermostat startup
- **WHEN** the first 30-second discovery retry executes
- **THEN** the thermostat binds to the humidity sensor and publishes its `current_humidity`

#### Scenario: Over-climate falls back to underlying humidity when external source is none
- **GIVEN** an `over_climate` thermostat with `humidity_source: none` whose first underlying climate reports `current_humidity: 55`
- **WHEN** the thermostat's `current_humidity` is read
- **THEN** `55` is returned
