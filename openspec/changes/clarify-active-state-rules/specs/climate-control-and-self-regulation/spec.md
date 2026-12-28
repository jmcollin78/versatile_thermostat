## ADDED Requirements

### Requirement: Observed climate thermostat activity
An `over_climate` thermostat SHALL expose `device_actives` as the identifiers of known active underlying devices, `nb_device_actives` as the list length, and `is_device_active` as true exactly when that list is nonempty. These observations SHALL be independent of the thermostat's effective mode. An unknown underlying activity SHALL NOT be included or treated as proof of physical inactivity.

#### Scenario: Thermostat off while an underlying climate is heating
- **GIVEN** an `over_climate` thermostat in `off` mode and an underlying climate in `heat` mode reporting `heating`
- **WHEN** observed activity is evaluated
- **THEN** the underlying climate appears in `device_actives` and `is_device_active` is true

#### Scenario: Ventilation is observed activity but not an HVAC call
- **GIVEN** an underlying climate in a non-off mode reporting `fan`
- **WHEN** observed activity and HVAC calls are evaluated
- **THEN** the climate appears in `device_actives` but not in `devices_calling_for_hvac`

#### Scenario: Underlying climate is unavailable
- **GIVEN** an underlying climate is `unknown` or `unavailable`
- **WHEN** observed activity is evaluated
- **THEN** the climate is not included in `device_actives` solely on the basis of its unavailable state

### Requirement: Observed activity of an underlying climate
An underlying climate in a known non-off mode SHALL be considered observed active when its effective action is known and is neither `idle` nor `off`. An unknown action SHALL NOT be treated as known activity.

#### Scenario: Underlying climate reports cooling
- **GIVEN** an underlying climate in a non-off mode reports `cooling`
- **WHEN** observed activity is evaluated
- **THEN** the climate is considered active

#### Scenario: Underlying climate reports idle
- **GIVEN** an underlying climate in a non-off mode reports `idle`
- **WHEN** observed activity is evaluated
- **THEN** the climate is considered inactive

### Requirement: Underlying climate off mode takes precedence
For an underlying climate in `off` mode, the thermostat SHALL consider the climate inactive and SHALL treat its effective action as `off`, even when the climate reports a contradictory action.

#### Scenario: Climate reports heating while off
- **GIVEN** an underlying climate in `off` mode reporting `hvac_action: heating`
- **WHEN** its activity and effective action are evaluated
- **THEN** it is not included in `device_actives` or `devices_calling_for_hvac`, and its effective action is `off`

### Requirement: Separate HVAC calls from observed activity
An `over_climate` thermostat SHALL expose `devices_calling_for_hvac` and SHALL expose `is_calling_for_hvac` as true exactly when that list is nonempty. In `heat`, `cool`, and the currently supported `auto` mode, a setpoint-controlled thermostat SHALL include an underlying climate with effective action `heating` or `cooling`, even if its action differs from the thermostat's requested direction.

#### Scenario: Climate cools while thermostat requests heat
- **GIVEN** a thermostat in `heat` mode and an underlying climate reporting effective action `cooling`
- **WHEN** HVAC calls are evaluated
- **THEN** the climate appears in `devices_calling_for_hvac` and `is_calling_for_hvac` is true

#### Scenario: Automatic mode retains its current thermal participation
- **GIVEN** a thermostat in `auto` mode and an underlying climate reporting effective action `heating`
- **WHEN** HVAC calls are evaluated
- **THEN** the climate appears in `devices_calling_for_hvac`

#### Scenario: Nonthermal action does not call HVAC
- **GIVEN** an underlying climate reporting effective action `fan` or `drying`
- **WHEN** HVAC calls are evaluated
- **THEN** that climate is not included in `devices_calling_for_hvac`

### Requirement: Nonthermal thermostat modes suppress HVAC calls
An `over_climate` thermostat in effective mode `off`, `sleep`, `fan_only`, or `dry` SHALL expose an empty `devices_calling_for_hvac` list and `is_calling_for_hvac` as false, irrespective of observed underlying activity.

#### Scenario: Off thermostat has a heating underlying
- **GIVEN** a thermostat in `off` mode and an underlying climate in `heat` mode reporting `heating`
- **WHEN** HVAC calls are evaluated
- **THEN** `devices_calling_for_hvac` is empty and `is_calling_for_hvac` is false

#### Scenario: Nonthermal thermostat mode suppresses a thermal call
- **GIVEN** a thermostat in `fan_only` or `dry` mode and an underlying climate reporting `heating`
- **WHEN** HVAC calls are evaluated
- **THEN** `devices_calling_for_hvac` is empty and `is_calling_for_hvac` is false

### Requirement: Missing climate action is simulated only from usable temperatures
When an underlying climate omits `hvac_action`, the thermostat SHALL simulate it using an available temperature pair and the climate mode. If no suitable temperature pair is available, the action SHALL be unknown and SHALL NOT cause an HVAC call.

#### Scenario: Climate action cannot be simulated
- **GIVEN** a climate in `heat` mode provides no `hvac_action` and neither device nor thermostat has a usable target and current temperature pair
- **WHEN** the action and HVAC calls are evaluated
- **THEN** the climate's effective action is unknown and it is not included in `devices_calling_for_hvac`

### Requirement: Aggregate observed HVAC actions
Except during sleep and recalibration, `hvac_action` SHALL reflect the best known or estimated underlying activity, not the requested action or HVAC call. Aggregation SHALL ignore unknown actions. `heating` and `cooling` together yield unknown; either alone precedes `fan`, `drying`, `idle`, and `off`. Without thermal action, `fan` and `drying` together yield unknown; either alone precedes `idle` and `off`. Otherwise `idle` precedes `off`; no known action yields unknown.

#### Scenario: Heating and idle
- **GIVEN** two underlying actions are `heating` and `idle`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `heating`

#### Scenario: Heating and cooling conflict
- **GIVEN** two underlying actions are `heating` and `cooling`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Heating and unknown
- **GIVEN** one underlying action is `heating` and another is unknown
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `heating`

#### Scenario: Thermal action and fan
- **GIVEN** two underlying actions are `heating` and `fan`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `heating`

#### Scenario: Fan and drying conflict
- **GIVEN** two underlying actions are `fan` and `drying`, with no thermal action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Fan and idle
- **GIVEN** two underlying actions are `fan` and `idle`, with no thermal action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `fan`

#### Scenario: All known actions are off
- **GIVEN** every known underlying action is `off`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `off`

#### Scenario: Thermostat requests heat but underlying climates are off
- **GIVEN** a setpoint-controlled thermostat in `heat` mode whose underlying climates are all known to be in `off` mode
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `off`, not `idle`

#### Scenario: No action is known
- **GIVEN** all underlying actions are unknown
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

## MODIFIED Requirements

### Requirement: Fan, swing, humidity, and action forwarding
An `over_climate` thermostat SHALL mirror supported features, fan modes, swing modes, and auxiliary heat capabilities from its first underlying climate, forward fan/swing/humidity/aux-heat commands to all underlying climates (throttling fan commands within 2 seconds of a prior command), and derive `hvac_action` from normalized underlying actions using the specified aggregation and simulation rules.

#### Scenario: Fan command propagated to all underlying climates
- **GIVEN** an `over_climate` thermostat controlling two underlying climate entities
- **WHEN** a user sets `fan_mode` to `high`
- **THEN** both underlying climate entities receive the `set_fan_mode` command for `high`

#### Scenario: Simulated HVAC action when underlying omits hvac_action
- **GIVEN** an underlying climate in `heat` mode whose state omits `hvac_action` while its target temperature exceeds its current temperature
- **WHEN** the thermostat computes its effective `hvac_action`
- **THEN** the thermostat reports `heating`

#### Scenario: Off thermostat still reports observed underlying heating
- **GIVEN** a thermostat in `off` mode with an underlying climate in `heat` mode reporting `heating`
- **WHEN** the thermostat computes its effective `hvac_action`
- **THEN** it reports `heating` without calling HVAC
