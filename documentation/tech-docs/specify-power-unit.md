# Power and Energy Unit Resolution

## Overview

Power and energy units are user-selectable at central and thermostat level, with an automatic adaptation to the unit of the configured sensors at central level. This note describes how a unit is resolved and where the internal watt normalization happens. The behaviour a user observes is specified in the `power-management` capability; this note covers the implementation choices behind it.

## Architecture

To support customizable and adaptive units, the power and energy unit resolution follows a clear hierarchy:

The configuration selector and translation keys use the internal lowercase values `w`, `kw`, and `auto`. At the Home Assistant entity boundary, these keys are converted to the legal display units `W` and `kW`. Conversion helpers must accept both representations so that values retrieved from Home Assistant and values obtained from configuration use the same conversion path.

### 1. Central Power Unit Resolution (Central Level)
The central power manager resolved unit is used for central operations, central sensors, and power shedding calculations. `_resolve_sensor_unit()` resolves it per sensor, in this order:
- **User Override**: If the user explicitly selects a power unit (`W` or `kW`) in the central power configuration, this unit is strictly respected for every central sensor.
- **Sensor Auto-adaptation**: If set to `Auto` (the default), the unit of each central sensor is read from its own `unit_of_measurement` (`current_power` from `power_sensor_entity_id`, `current_max_power` from `max_power_sensor_entity_id`). The `power_unit` property exposes the unit resolved from `power_sensor_entity_id`, which drives the central sensors and the boiler power threshold.
- **Forced Fallback**: If the unit cannot be fetched dynamically at runtime (during startup when the sensor is not yet available, or when its state or attribute is unavailable), the unit falls back to `W` to avoid invalid state representations.

### 2. VTherm Power Unit Resolution (VTherm Level)
Each VTherm has its own power unit, independent from the central unit, applied to its `device_power` configuration and to its own power/energy sensors (`MeanPowerSensor`, `EnergySensor`).
- **Explicit choice only**: The unit is chosen from `W` or `kW` (defaulting to `W`). There is no `Auto` mode at this level because `device_power` is a manually entered value, not a sensor.
- **Scope**: This unit drives the interpretation of `device_power` and the display unit of the VTherm's own sensors. It does not affect the central unit.

### 3. Internal Normalized Calculations (Always in Watts)
Instead of dealing with unit conversions back and forth inside individual calculations and algorithms (which clutter the code and introduce high potential for bugs), **all internal calculations are executed strictly in Watts (`W`) and Watt-hours (`Wh`)**. This choice ensures a consistent and robust unit for all intermediate algorithmic evaluations (shedding, startup capability, available power, cumulative boiler sums, and energy accumulation).
- **Input Normalization (Boundary)**:
  - Whenever a VTherm's `device_power` configuration is read, it is normalized to Watts on-the-fly (multiplied by 1000 if the VTherm's unit is `kW`).
  - Whenever the main power sensor's or maximum power sensor's state value is retrieved, it is normalized to Watts if the sensor's current unit of measurement is `kW` (multiplied by 1000).
  - The restored total energy value (`total_energy`), persisted in the VTherm's configured unit, is converted **once** to Watt-hours on restore to align internal storage on Watt-hours.
- **Core Processing**:
  - Functions such as `calculate_shedding()` and `check_power_available()` in `FeatureCentralPowerManager`, as well as the energy accumulation (`total_energy`), operate completely with raw Watts / Watt-hours. No mixed-unit branching or unit verification occurs inside the core business logic.
- **Output De-normalization (Boundary / Display)**:
  - Values written back to sensors (`MeanPowerSensor`, `EnergySensor`, `TotalPowerActiveDeviceForBoilerSensor`) or exposed in state attributes (`add_custom_attributes`) are converted from Watts / Watt-hours to their designated display unit on-the-fly when stored or outputted.

### Unit Resolution Flow

```mermaid
flowchart TD
    Start([Resolve Central Power Unit]) --> Choice{Is central CONF_POWER_UNIT configured?}
    Choice -->|User selected W| Watts[Return W / Wh]
    Choice -->|User selected kW| Kilowatts[Return kW / kWh]
    Choice -->|User selected Auto / Empty| GetSensorState[Get State of power_sensor_entity_id]

    GetSensorState --> SensorChoice{Does sensor have unit_of_measurement?}
    SensorChoice -->|W| Watts
    SensorChoice -->|kW| Kilowatts
    SensorChoice -->|None / Invalid| Fallback[Force to W]

    Fallback --> Watts
```

## Class & Attribute Changes

### Configuration Schema
`CONF_POWER_UNIT` (`power_unit`) is a configuration option of the integration's schemas.

- **Files**: [const.py](../../custom_components/versatile_thermostat/const.py), [config_schema.py](../../custom_components/versatile_thermostat/config_schema.py)
- **Schema**:
  - `STEP_CENTRAL_POWER_DATA_SCHEMA` (central configuration) carries `CONF_POWER_UNIT` as a dropdown with `W`, `kW` and `Auto`, defaulting to `Auto`. `STEP_NON_CENTRAL_POWER_DATA_SCHEMA` has no such field: no power sensor exists at that level, sensors are central-only.
  - `STEP_MAIN_DATA_SCHEMA` (VTherm's main schema, next to `CONF_DEVICE_POWER`) carries `CONF_POWER_UNIT` with `W` or `kW`, defaulting to `W`.

### Configuration Migration
Config entries upgraded from a version without `CONF_POWER_UNIT` get a unit that preserves the one their sensors already displayed, so Home Assistant long-term statistics stay continuous.

- **Files**: [__init__.py](../../custom_components/versatile_thermostat/__init__.py), [const.py](../../custom_components/versatile_thermostat/const.py)
- **Logic** (the `if version <= 203:` block of `async_migrate_entry`, applied only when `CONF_POWER_UNIT` is absent):
  - For every VTherm (excluding the central configuration) that has `CONF_DEVICE_POWER`: `W` when `device_power > THRESHOLD_POWER_WATT_KILO` (`100`), `kW` otherwise. This reproduces the historical heuristic so the already-displayed unit is kept.
  - For the central configuration: `Auto`, so the unit is resolved from the sensors.

### Central Power Feature Manager
The central power manager is the source of truth for the central units and performs the unit-converted power operations.

- **File**: [feature_central_power_manager.py](../../custom_components/versatile_thermostat/feature_central_power_manager.py)
- **Resolution**: `_resolve_sensor_unit(entity_id)` returns the configured unit when it is `W` or `kW`, else the `unit_of_measurement` of that sensor, else `W`. `power_unit` is `_resolve_sensor_unit()` applied to `power_sensor_entity_id`.
- **Helpers**: `to_watts()` and `from_watts()` delegate to `power_to_watts()` / `power_from_watts()` (`const.py`), which accept both the selector keys (`w`, `kw`, `auto`) and the Home Assistant units (`W`, `kW`).
- **Calculation**: the internal algorithms (`calculate_shedding()`, the available-power check) work on `current_power` and `current_max_power`, normalized to Watts by `_resolve_sensor_unit()` when they are read from their sensors. A thermostat's `device_power` is normalized the same way in its own `PowerManager`, which owns `vtherm.power_unit`.

### Sensors

#### MeanPowerSensor & EnergySensor
These sensors strictly use the respective VTherm's own configured power unit, rather than the central power manager's unit, avoiding sudden visual unit disruptions.

- **File**: [sensor.py](../../custom_components/versatile_thermostat/sensor.py)
- **Properties**:
  - `native_unit_of_measurement` in `MeanPowerSensor`:
    - Directly return the VTherm's configured `power_unit` (either `W` or `kW`, defaulting to `W`).
  - `native_unit_of_measurement` in `EnergySensor`:
    - Returns `UnitOfEnergy.WATT_HOUR` if the VTherm's power unit is `W`, or `UnitOfEnergy.KILO_WATT_HOUR` if the VTherm's power unit is `kW`.
- **No heuristic**: the sensors take the unit from the thermostat configuration; they no longer infer it from `THRESHOLD_POWER_WATT_KILO`.
- **Value Output**:
  - Although computed and accumulated in Watts / Watt-hours internally, the values assigned to `_attr_native_value` inside `async_my_climate_changed()` are converted on-the-fly to the VTherm's configured unit via `from_watts()` (or its energy equivalent).
  - `total_energy` is persisted in the unit associated with `power_unit` (`Wh` for W, `kWh` for kW), with `total_energy_unit` identifying that unit. On restore, legacy states fall back to the previously persisted `configuration.power_unit`, then to the migrated current configuration when no historical unit is available. A restored unit that differs from the configured unit is converted and immediately rewritten in the configured unit.

#### TotalPowerActiveDeviceForBoilerSensor
This sensor carries the central manager's resolved unit, which is also what its `native_unit_of_measurement` returns.

- **File**: [sensor.py](../../custom_components/versatile_thermostat/sensor.py)
- **Properties**:
  - `native_unit_of_measurement`: the central power manager's resolved unit, `W` when it is unavailable.
- **Summation**: `calculate_total_power()` normalizes each active thermostat's `mean_cycle_power` to Watts (`to_watts(entity.power_manager.mean_cycle_power, entity.power_unit)`), sums them, then converts the total to the sensor unit with `from_watts()` before writing `_attr_native_value`.

#### Boiler activation power threshold
The `ActivateBoilerPowerThresholdNumber` exposes the same resolved unit as the central boiler power sensor. Both values are normalized to Watts before comparison. Restored historical threshold values without a stored unit are treated as Watts, then converted to the current display unit.

### Extra State Attributes
The resolved units are exposed in the `power_manager` dictionary of `add_custom_attributes()` so a diagnosis shows the unit a value is expressed in.

- **File**: [feature_power_manager.py](../../custom_components/versatile_thermostat/feature_power_manager.py)
- **Values**: `power_unit` and `energy_unit` come from the thermostat's own configuration, `central_power_unit` from the central manager. `device_power` and `mean_cycle_power` are converted to `power_unit`, `current_power` and `current_max_power` to `central_power_unit`.

### Translations
The `power_unit` key sits in the `data`/`data_description` sections of the relevant steps of `strings.json`, with a `selector` block whose `translation_key` carries the option labels (`W`, `kW`, `Auto`). The same keys exist in every file under `translations/`.

---

## Tests

| Area | Test file |
| --- | --- |
| Unit of the thermostat measurement entities (`W`/`kW`, `Wh`/`kWh`) | `tests/test_sensors.py` |
| Normalization helpers and the `W` fallback of an absent or invalid central unit | `tests/test_central_power_manager.py` |
| Available values of the thermostat (`W`, `kW`) and central (`W`, `kW`, `Auto`) configuration forms | `tests/test_config_flow.py` |
| A thermostat configured in `kW` normalized before the available-power calculation | `tests/test_power.py` |
| Boiler sensor unit, mixed-unit summation, activation thresholds and legacy threshold restoration | `tests/test_central_boiler.py` |
| `CONF_POWER_UNIT` migration at the `99` / `100` / `101` boundaries and central `Auto` | `tests/test_migration.py` |
| Persisted energy continuity when the configured unit changes | `tests/test_state_manager.py` |
