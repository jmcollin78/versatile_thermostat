# Central Boiler Feature Documentation

## Overview

This document describes the central boiler feature of the Versatile Thermostat integration for Home Assistant. The central boiler feature enables coordinated control of a central heating system (such as a boiler or furnace) based on the activation status and power consumption of multiple VTherm instances.

The architecture uses a manager-based pattern to:

- Monitor the number of active VTherm devices
- Track the total active power consumption
- Activate/deactivate a central boiler based on configurable thresholds
- Provide real-time metrics and state information through sensor entities

## Class Diagram

```mermaid
classDiagram
    class BaseThermostat {
        <<abstract>>
        -bool is_used_by_central_boiler
        -List~UnderlyingEntity~ _underlyings
        -PowerManager power_manager
        -List~UnderlyingEntity~ activable_underlying_entities
        -List~UnderlyingEntity~ device_actives
        +post_init()
        +update_states()
        +async_control_heating()
      +init_underlyings_completed()
    }

    class VersatileThermostatAPI {
        <<singleton>>
        -HomeAssistant _hass
        -FeatureCentralBoilerManager _central_boiler_manager
        -Dict~str, ConfigEntry~ _entries
        #get_vtherm_api(hass) VersatileThermostatAPI
        +find_central_configuration() ConfigEntry
        +init_vtherm_links()
        +reset_vtherm_api()
        +central_boiler_manager property
    }

    class FeatureCentralBoilerManager {
        <<manager>>
        -HomeAssistant _hass
        -VersatileThermostatAPI _vtherm_api
        -bool _is_configured
        -bool _is_ready
        -bool _is_on
        -Dict~str, Any~ _service_activate
        -Dict~str, Any~ _service_deactivate
        -Entity _central_boiler_entity
        -NumberEntity _nb_active_device_threshold_number_entity
        -NumberEntity _total_power_active_threshold_number_entity
        -NbActiveDeviceForBoilerSensor _nb_active_device_number_entity
        -TotalPowerActiveDeviceForBoilerSensor _total_power_active_entity
        -int _activation_delay_sec
        -bool _activation_delay_elapsed
        -str _waiting_boiler_command_entity_id
        -Dict~str, Any~ _last_activated_service
        -List~tuple~ _on_periods
        -bool _vtherms_starting
        -CentralBoilerDecision _decision
        +post_init(entry_infos)
        +start_listening(force)
        +calculate_central_boiler_state(event)
        +call_service(service_config)
        +register_central_boiler(entity)
        +register_nb_device_active_boiler(entity)
        +register_total_power_active_boiler(entity)
        +refresh_central_boiler_custom_attributes()
        +was_on_between(start, end) bool
        +nb_active_device_for_boiler int
        +total_power_active_for_boiler float
        +is_nb_active_active_for_boiler_exceeded bool
        +is_total_power_active_for_boiler_exceeded bool
        +is_configured bool
        +is_ready bool
        +is_on bool
        +is_detected bool
        +decision CentralBoilerDecision
    }

    class NbActiveDeviceForBoilerSensor {
        <<sensor>>
        -HomeAssistant _hass
        -str _config_id
        -str _device_name
        -List~BaseThermostat~ _entities
        -List~str~ _attr_active_device_ids
        -Callable _cancel_listener_nb_active
        +listen_vtherms_entities()
        +calculate_nb_active_devices(event)
        +active_device_ids list
        +icon str
        +state_class SensorStateClass
    }

    class TotalPowerActiveDeviceForBoilerSensor {
        <<sensor>>
        -HomeAssistant _hass
        -str _config_id
        -str _device_name
        -List~BaseThermostat~ _entities
        -List~str~ _attr_active_device_ids
        -Callable _cancel_listener_power
        +listen_vtherms_entities()
        +calculate_total_power(event)
        +active_device_ids list
        +icon str
        +device_class SensorDeviceClass
        +state_class SensorStateClass
    }

    VersatileThermostatAPI "1" *-- "1" FeatureCentralBoilerManager : manages
    FeatureCentralBoilerManager "1" *-- "1" NbActiveDeviceForBoilerSensor : monitors
    FeatureCentralBoilerManager "1" *-- "1" TotalPowerActiveDeviceForBoilerSensor : monitors
    FeatureCentralBoilerManager "1..*" --> "0..*" BaseThermostat : controls
    NbActiveDeviceForBoilerSensor "1" --> "0..*" BaseThermostat : observes
    TotalPowerActiveDeviceForBoilerSensor "1" --> "0..*" BaseThermostat : observes
```

## Components

### VersatileThermostatAPI

The singleton API class that manages all global Versatile Thermostat functionality, including the central boiler feature.

**Key Responsibilities:**
- Provides centralized access to the boiler manager via `central_boiler_manager` property
- Manages initialization of all VTherm links and sensors
- Stores and retrieves central configuration settings
- Manages the lifecycle of the API instance

**Key Methods:**
- `get_vtherm_api(hass)`: Returns or creates the singleton API instance
- `init_vtherm_links(entry_id)`: Initializes all VTherm entities and links
- `central_boiler_manager`: Property providing access to the boiler manager

### FeatureCentralBoilerManager

The core manager for central boiler functionality, responsible for determining when the boiler should be activated or deactivated.

**Key Attributes:**
- `_is_configured`: Indicates if activation/deactivation services are configured
- `_is_ready`: Indicates if all required entities are registered and available
- `_is_on`: Current boiler state (True=on, False=off, None=unknown)
- `_service_activate`: Service configuration for boiler activation
- `_service_deactivate`: Service configuration for boiler deactivation
- `_activation_delay_sec`: Optional delay before activating the boiler
- `_activation_delay_elapsed`: True once the delay elapsed, so a deferred command is sent at the next opportunity
- `_central_boiler_entity`: The boiler entity the events and custom attributes are attached to
- `_nb_active_device_number_entity`: Reference to sensor tracking active device count
- `_total_power_active_entity`: Reference to sensor tracking total active power
- `_waiting_boiler_command_entity_id`: Target entity whose unreachable state defers the service call
- `_last_activated_service`: Service kept by the keep-alive feature, re-sent periodically
- `_on_periods`: On periods of the last 24 hours, each one stored as `(start, end)` with an open end while the boiler is on
- `_vtherms_starting`: True during Home Assistant startup and global reload, while the demand cannot be trusted

**Key Responsibilities:**
1. **Configuration Management**: Loads and validates service configurations during initialization
2. **Entity Registration**: Registers sensor and number entities as they become available
3. **State Calculation**: Monitors thresholds and calculates boiler activation state
4. **Service Invocation**: Calls Home Assistant services to activate/deactivate the boiler, defers a call while its target entity is unavailable and retries it when the entity recovers
5. **State Monitoring**: Listens to changes in device count and power consumption
6. **History**: Records the boiler on periods so the last 24 hours can be queried with `was_on_between()`

**Properties:**
- `is_configured`, `is_ready`, `is_on`: raw manager states, `is_on` staying `None` until the first decision
- `is_detected`: `is_on` coerced to a boolean, for consumers that cannot handle an unknown state

**Decision Logic:**
The boiler is activated if either condition is met:
- Number of active VTherm devices exceeds the threshold, OR
- Total active power consumption exceeds the threshold

When a decider plugin is registered through `vtherm_api` (`VThermAPI.register_central_boiler_decider`), its on / off answer replaces these two conditions; see [CentralBoilerDecision](#centralboilerdecision).

**Key Methods:**
- `post_init(entry_infos)`: Initializes the manager with configuration data, keeping `_is_on` across a reload
- `start_listening(force)`: Starts monitoring entity state changes and arms the keep-alive timer
- `calculate_central_boiler_state(event)`: Core logic determining boiler on/off state
- `register_*()`: Registers dependent entities
- `refresh_central_boiler_custom_attributes()`: Updates boiler entity attributes
- `was_on_between(start, end)`: True when the boiler was on at some point in the interval, over the retained periods

### CentralBoilerDecision

`central_boiler_decision.py`. Owned by the manager (`FeatureCentralBoilerManager.decision`) and returned by `VersatileThermostatAPI._get_central_boiler_runtime()`: it is the central boiler as the `vtherm_api` facade reaches it (`InterfaceCentralBoilerRuntime`).

- `decide()`: computes the threshold rule, asks the registered decider with a `CentralBoilerDecisionRequest` (`threshold_decision`, `is_on`) and returns its answer when it is a bool. Without a decider, with an answer `None`, an exception (logged as an error) or another value (logged as a warning), the threshold rule decides; the answer of a decider that removed its registration while answering is not applied either. Both decision points of the manager call it: `calculate_central_boiler_state` and the re-check of `_activate_later` at the end of the activation delay.
- `request_decision()`: a decision requested by the decider (or by its registration or removal) is scheduled with `eager_start=False`, after the caller; it never runs inside another decision, whose non-blocking service call starts its handler at once. The `vtherm_api` facade has checked the event loop thread before calling it. A request made while the decider answers raises `RuntimeError`: that decision falls back to the thresholds, and no chain of decisions starts.
- `central_configuration_changed(loaded)`: set by `post_init` (loaded) and by the unload of the central configuration entry (not loaded). While it is not loaded, the decider is not asked, requested decisions do nothing and `is_configured` is false for the facade; with a decider registered, `decide()` returns the state the core last applied (`None` while unknown), so a reload of the central configuration, or turning its boiler off, does not switch the boiler (a configured keep-alive still resends the last command). The manager's own state is not changed.
- `log_suffix`: the event log message of an activation or a deactivation ends with `- decided by <module>.<class>` when the decider's answer was applied.

Only `Exception` is caught around the decider, as for every plugin call of the core.

### BaseThermostat

The base class for all thermostat instances that can control the central boiler.

**Key Attributes Relevant to Boiler Control:**
- `is_used_by_central_boiler`: Boolean indicating if this VTherm controls the boiler
- `device_actives` / `is_device_active`: Observed activity of underlying devices
- `devices_calling_for_boiler` / `is_calling_for_boiler`: Separate eligibility view used for climate thermostats
- `power_manager.mean_cycle_power`: Average power consumption in the current cycle
- `activable_underlying_entities`: List of controllable entities (for power calculation)

**Interaction with Boiler Manager:**
- Provides boiler-eligible underlying IDs for climate thermostat counts; other types retain observed-device counting
- Provides full mean cycle power for an eligible climate thermostat, and zero when it has no eligible underlying
- Provides power consumption metrics for other thermostat types
- Can request boiler manager to refresh its custom attributes
- At the end of `init_underlyings_completed()`, after `reset_last_change_time_from_vtherm()`, refreshes only the active-device counter. The existing `is_ready` early return prevents premature refreshes; nonparticipants and missing API, manager or counter references are skipped. The boiler decision follows through the manager's demand-sensor listener, without directly refreshing power or commanding the boiler.

### NbActiveDeviceForBoilerSensor

A sensor entity that tracks the number of VTherm devices actively demanding heating/cooling and configured to control the central boiler.

**Key Attributes:**
- `_attr_native_value`: Current count of active devices
- `_attr_active_device_ids`: List of entity IDs of active devices
- `_entities`: List of BaseThermostat instances that control the boiler

**Key Responsibilities:**
- Monitors all VTherm devices configured for central boiler control
- For `over_climate`, listens for changes to `specific_states.devices_calling_for_boiler`; for other types, retains the `specific_states.nb_device_actives` filter
- Calculates eligible-device counts for climate thermostats and observed-device counts for other types
- Maintains the list of contributing underlying device IDs
- Updates the manager with new calculations

**Sensor Properties:**
- **Name**: "Nb device active for boiler"
- **Icon**: "mdi:heat-wave"
- **State Class**: MEASUREMENT
- **Extra Attributes**: `active_device_ids` (list of entity IDs)

### TotalPowerActiveDeviceForBoilerSensor

A sensor entity that tracks the total power consumption of all VTherm devices actively controlling the central boiler.

**Key Attributes:**
- `_attr_native_value`: Current total power in watts
- `_attr_active_device_ids`: List of entity IDs contributing to power
- `_entities`: List of BaseThermostat instances being monitored

**Key Responsibilities:**
- Monitors VTherm mean cycle power and, for `over_climate`, boiler eligibility changes
- Adds the full mean cycle power of an `over_climate` thermostat only when `devices_calling_for_boiler` is nonempty; it does not scale power by the number of eligible underlyings
- Retains mean-cycle-power aggregation for other thermostat types
- Maintains the list of contributing device entity IDs
- Updates the manager with new power calculations

**Sensor Properties:**
- **Name**: "Total power active for boiler"
- **Icon**: "mdi:flash-auto"
- **Device Class**: POWER
- **Unit of Measurement**: W (watts)
- **State Class**: MEASUREMENT
- **Extra Attributes**: `active_device_ids` (list of entity IDs)

## Interaction Flow

### Initialization

```
1. VersatileThermostatAPI is instantiated
   ↓
2. FeatureCentralBoilerManager is created (internal to API)
   ↓
3. Configuration is loaded via post_init()
   ↓
4. NbActiveDeviceForBoilerSensor is created and registers with manager
   ↓
5. TotalPowerActiveDeviceForBoilerSensor is created and registers with manager
   ↓
6. Number entities (thresholds) are created and register with manager
   ↓
7. Central boiler entity registers with manager
   ↓
8. init_vtherm_links() rearms both demand-sensor listeners on participant VTherms
   ↓
9. Selected VTherms start; each ready VTherm refreshes the active-device counter
   at the end of init_underlyings_completed()
   ↓
10. The manager monitors demand-sensor changes; global startup completion
    releases the existing startup guard
```

Underlyings can report usable states after global startup completion. The readiness refresh also covers this ordering and single-entry reloads, without relying on a global startup notification. A count of zero before the device states are known is legitimate; unknown or unavailable devices are excluded while other active devices remain counted.

### State Change Processing

```
When a participating BaseThermostat publishes a state:
   ↓
1. The count listener compares `specific_states.devices_calling_for_boiler`
   for `over_climate`, or `specific_states.nb_device_actives` for other types
   ↓
2. Independently, the power listener compares `power_manager.mean_cycle_power`
   and, for `over_climate`, `specific_states.devices_calling_for_boiler`
   ↓
3. Each qualifying listener recalculates its value and active_device_ids,
   writes its sensor state and refreshes the boiler's custom attributes
   ↓
4. FeatureCentralBoilerManager.calculate_central_boiler_state() is triggered
   ↓
5. Manager evaluates thresholds:
      - nb_active_device >= threshold? OR
      - total_power >= threshold?
   ↓
6. If state changed:
      - Call activation service (with optional delay), or
      - Call deactivation service
   ↓
7. Update manager state and send events
```

The first usable underlying state takes the initialization branch of `UnderlyingEntity._underlying_changed()`, which returns before its nominal counter refresh. `BaseThermostat.init_underlyings_completed()` supplies that refresh once the thermostat is ready. Subsequent underlying events retain their nominal direct counter refresh alongside the filtered VTherm listener.

Repeated readiness notifications, including climate thermostats with valve regulation, can recalculate the same count. Equal sensor states do not trigger another state-change decision; the manager also avoids redundant boiler commands and preserves an already scheduled activation timer.

### Listener Symmetry and Cleanup

Both demand sensors subscribe to the same population: the entity IDs of VTherms participating in central boiler control, never their underlying IDs. The count filter follows eligibility-list changes for `over_climate` and the existing observed-count changes for other types. The power filter also notices eligibility changes when mean cycle power is unchanged.

`init_vtherm_links(entry_id)` invokes `reload_central_boiler_binary_listener()` and `reload_central_boiler_entities_list()`. Each sensor's `listen_vtherms_entities()` cancels its previous listener and rebuilds its participant list before subscribing. Added, removed and reloaded participants are therefore reflected in the current subscription.

Removal calls the sensors' explicit `async_will_remove_from_hass()` cleanup, which cancels the current listener. The count listener is not additionally registered through `async_on_remove`. Counter updates write sensor and boiler states, not VTherm states, so they cannot trigger their own subscription in a loop.

### Boiler Activation Decision

```
calculate_central_boiler_state(event):
    ↓
    if not is_ready:
        return  # Manager not fully configured
    ↓
    active = decision.decide()
             # the registered decider's on / off answer, else
             # is_nb_active_active_for_boiler_exceeded OR
             # is_total_power_active_for_boiler_exceeded
    ↓
    if state_changed:
        if active:
            if activation_delay > 0:
                schedule activation after delay
            else:
                activate immediately
        else:
            deactivate immediately (cancel any pending activation)
```

## Configuration

The central boiler feature requires:

1. **Service Configuration**:
   - `CONF_CENTRAL_BOILER_ACTIVATION_SRV` (`central_boiler_activation_service`): Service to call for boiler activation
   - `CONF_CENTRAL_BOILER_DEACTIVATION_SRV` (`central_boiler_deactivation_service`): Service to call for boiler deactivation
   - `CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC` (`central_boiler_activation_delay_sec`): Optional activation delay
   - `CONF_KEEP_ALIVE_BOILER_DELAY_SEC` (`keep_alive_boiler_delay_sec`, default `0` = disabled): Periodic re-send interval of the last boiler command

2. **Threshold Entities**:
   - Number entity for active device count threshold
   - Number entity for total power threshold

3. **Sensor Entities**:
   - Sensor for current active device count
   - Sensor for current total power consumption

4. **Central Boiler Entity**:
   - A binary sensor or switch entity representing the boiler state

## State Management

The manager maintains three key states:

| State           | Meaning                                | When Set                   |
| --------------- | -------------------------------------- | -------------------------- |
| `is_configured` | Services are properly configured       | During post_init()         |
| `is_ready`      | All 4 required entities are registered | When last entity registers |
| `is_on`         | Boiler is currently on                 | During state calculation   |

The manager is only ready (`is_ready=True`) when:
- `is_configured` is True
- All 4 required entities are registered:
  1. Number threshold for active devices
  2. Number threshold for total power
  3. Sensor for active device count
  4. Sensor for total power
- The central boiler entity is registered

## Key Features

### Dual-Threshold Activation

The boiler activates if **either** threshold is exceeded:
- Number of active devices ≥ configured threshold, **OR**
- Total active power ≥ configured power threshold

This allows flexible boiler control based on different scenarios:
- Activate if many thermostats demand heat (device count)
- Activate if one thermostat demands significant power (power consumption)

### Delayed Activation

An optional activation delay can be configured to prevent boiler cycling. The delay:
- Is applied only on activation
- Can be cancelled if another deactivation condition occurs
- Ends with a new decision (`decision.decide()`): a decider that answers off then cancels the activation
- Is used to smooth out rapid on/off transitions

### Startup Guard

No boiler decision is taken while the demand cannot be trusted: `_vtherms_starting` is set during Home Assistant startup and global reload, and both demand sensors must report a known value. A thermostat that reports its count late is therefore counted, and a premature boiler activation is avoided.

### Deferred Command on Unavailable Target

When the boiler command entity is `unavailable`, the manager remembers it in `_waiting_boiler_command_entity_id`, subscribes to it and sends the pending command as soon as it reports a usable state, because the demand may not change in the meantime. An `unknown` entity is considered loaded and receives the command. When the activation delay expires while the entity is still unavailable, `_activation_delay_elapsed` is set so the command is sent at the next evaluation instead of restarting the delay.

### Keep-Alive

When `keep_alive_boiler_delay_sec` is positive, the manager re-sends `_last_activated_service` on every interval so a boiler that lost its command recovers by itself. The keep-alive is skipped while an activation delay is pending, because the boiler state is not settled yet.

### Real-Time Monitoring

Both sensor entities provide:
- Current calculated values (device count, total power)
- Lists of contributing device entity IDs
- Automatic refresh when thresholds change

### Event Logging

The feature sends VTherm-specific events on boiler state changes:
- a `versatile_thermostat_central_boiler_event` event (`EventType.CENTRAL_BOILER_EVENT`) with activation/deactivation details
- Includes threshold values for diagnostics

### On-Period History

`_set_is_on()` records each boiler on period in `_on_periods` and drops the periods older than 24 hours. Periods are stored as `(start, end)`, the end staying `None` while the boiler is on, so `was_on_between(start, end)` can answer whether the boiler was on during any interval of the retained window.

## Testing Considerations

For testing purposes, the manager provides:
- `_set_nb_active_device_threshold()`: Manually set device count threshold
- `_set_total_power_active_threshold()`: Manually set power threshold

These methods allow unit tests to verify the boiler state calculation logic without requiring complex test fixtures.

## Error Handling

The feature handles several error scenarios:

1. **Incomplete Configuration**: Logs warnings if entities are not fully registered
2. **Service Failures**: Catches `HomeAssistantError` and logs error messages
3. **Missing Entities**: Gracefully handles missing threshold or sensor entities
4. **State Unavailability**: Treats unavailable values as None and skips thresholds

## Performance Considerations

The feature uses event-driven state monitoring:
- Listening is managed via `async_track_state_change_event`
- Only relevant entity state changes trigger calculations
- No polling or periodic recalculation; the keep-alive is the only periodic call, and only when it is configured
- Listeners are properly cleaned up on removal

---

*This documentation reflects the architecture as of the current implementation. See the source files for the most up-to-date implementation details.*
