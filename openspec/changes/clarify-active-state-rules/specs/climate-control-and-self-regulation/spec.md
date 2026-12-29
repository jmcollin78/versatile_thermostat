## ADDED Requirements

### Requirement: Observed climate thermostat activity
An `over_climate` thermostat SHALL expose `device_actives` as the identifiers of known active underlying devices, `nb_device_actives` as the list length, and `is_device_active` as true exactly when that list is nonempty. These observations SHALL be independent of the thermostat's effective mode. An unknown underlying activity SHALL NOT be included or treated as proof of physical inactivity.

#### Scenario: Thermostat off while an underlying climate is heating
- **GIVEN** an `over_climate` thermostat in `VThermHvacMode_OFF` and an underlying climate in `VThermHvacMode_HEAT` reporting `HVACAction.HEATING`
- **WHEN** observed activity is evaluated
- **THEN** the underlying climate appears in `device_actives` and `is_device_active` is true

#### Scenario: Ventilation is observed activity but not eligible for boiler demand
- **GIVEN** an underlying climate in a mode other than `VThermHvacMode_OFF` reporting `HVACAction.FAN`
- **WHEN** observed activity and boiler eligibility are evaluated
- **THEN** the climate appears in `device_actives` but not in `devices_calling_for_boiler`

#### Scenario: Underlying climate is unavailable
- **GIVEN** an underlying climate is `unknown` or `unavailable`
- **WHEN** observed activity is evaluated
- **THEN** the climate is not included in `device_actives` solely on the basis of its unavailable state

### Requirement: Observed activity of an underlying climate
An underlying climate in a known mode other than `VThermHvacMode_OFF` SHALL be considered observed active when its effective action is known and is neither `HVACAction.IDLE` nor `HVACAction.OFF`. An unknown action (a value that is not a Home Assistant `HVACAction` member) SHALL NOT be treated as known activity.
`HVACAction.PREHEATING` SHALL be normalized to `HVACAction.HEATING`. `HVACAction.DEFROSTING` SHALL remain a known effective action and SHALL be considered observed active.

#### Scenario: Underlying climate reports cooling
- **GIVEN** an underlying climate in a mode other than `VThermHvacMode_OFF` reports `HVACAction.COOLING`
- **WHEN** observed activity is evaluated
- **THEN** the climate is considered active

#### Scenario: Underlying climate reports idle
- **GIVEN** an underlying climate in a mode other than `VThermHvacMode_OFF` reports `HVACAction.IDLE`
- **WHEN** observed activity is evaluated
- **THEN** the climate is considered inactive

#### Scenario: Preheating is normalized to heating
- **GIVEN** an underlying climate in a known mode other than `VThermHvacMode_OFF` reports `HVACAction.PREHEATING`
- **WHEN** its effective action and observed activity are evaluated
- **THEN** its effective action is `HVACAction.HEATING` and the climate is considered active

#### Scenario: Defrosting is known observed activity
- **GIVEN** an underlying climate in a known mode other than `VThermHvacMode_OFF` reports `HVACAction.DEFROSTING`
- **WHEN** its effective action and observed activity are evaluated
- **THEN** its effective action is `HVACAction.DEFROSTING` and the climate is considered active

### Requirement: Underlying climate off mode takes precedence
For an underlying climate in `VThermHvacMode_OFF`, the thermostat SHALL consider the climate inactive and SHALL treat its effective action as `HVACAction.OFF`, even when the climate reports a contradictory action.

#### Scenario: Climate reports heating while off
- **GIVEN** an underlying climate in `VThermHvacMode_OFF` reporting `HVACAction.HEATING`
- **WHEN** its activity and effective action are evaluated
- **THEN** it is not included in `device_actives` or `devices_calling_for_boiler`, and its effective action is `HVACAction.OFF`

### Requirement: Separate boiler eligibility from observed activity
An `over_climate` thermostat SHALL expose `devices_calling_for_boiler` and SHALL expose `is_calling_for_boiler` as true exactly when that list is nonempty. In `VThermHvacMode_HEAT`, `VThermHvacMode_COOL`, and the currently supported `VThermHvacMode_AUTO`, a setpoint-controlled thermostat SHALL include an underlying climate with effective action `HVACAction.HEATING` or `HVACAction.COOLING`, even if its action differs from the thermostat's requested direction.

#### Scenario: Climate cools while thermostat requests heat
- **GIVEN** a thermostat in `VThermHvacMode_HEAT` and an underlying climate reporting effective action `HVACAction.COOLING`
- **WHEN** boiler eligibility is evaluated
- **THEN** the climate appears in `devices_calling_for_boiler` and `is_calling_for_boiler` is true

#### Scenario: Automatic mode retains its current thermal participation
- **GIVEN** a thermostat in `VThermHvacMode_AUTO` and an underlying climate reporting effective action `HVACAction.HEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** the climate appears in `devices_calling_for_boiler`

#### Scenario: Preheating can call the boiler
- **GIVEN** a thermostat in `VThermHvacMode_HEAT`, `VThermHvacMode_COOL`, or `VThermHvacMode_AUTO` and an underlying climate reporting `HVACAction.PREHEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** the effective action is `HVACAction.HEATING` and the climate appears in `devices_calling_for_boiler`

#### Scenario: Nonthermal action is not eligible for boiler demand
- **GIVEN** an underlying climate reporting effective action `HVACAction.FAN`, `HVACAction.DRYING`, or `HVACAction.DEFROSTING`
- **WHEN** boiler eligibility is evaluated
- **THEN** that climate is not included in `devices_calling_for_boiler`

### Requirement: Nonthermal thermostat modes suppress boiler eligibility
An `over_climate` thermostat in effective mode `VThermHvacMode_OFF`, `VThermHvacMode_SLEEP`, `VThermHvacMode_FAN_ONLY`, or `VThermHvacMode_DRY` SHALL expose an empty `devices_calling_for_boiler` list and `is_calling_for_boiler` as false, irrespective of observed underlying activity.

#### Scenario: Off thermostat has a heating underlying
- **GIVEN** a thermostat in `VThermHvacMode_OFF` and an underlying climate in `VThermHvacMode_HEAT` reporting `HVACAction.HEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** `devices_calling_for_boiler` is empty and `is_calling_for_boiler` is false

#### Scenario: Nonthermal thermostat mode suppresses a thermal call
- **GIVEN** a thermostat in `VThermHvacMode_FAN_ONLY` or `VThermHvacMode_DRY` and an underlying climate reporting `HVACAction.HEATING`
- **WHEN** boiler eligibility is evaluated
- **THEN** `devices_calling_for_boiler` is empty and `is_calling_for_boiler` is false

### Requirement: Missing climate action is simulated only from usable temperatures
When an underlying climate omits `hvac_action`, the thermostat SHALL simulate it using an available temperature pair and the climate mode. If no suitable temperature pair is available, the action SHALL be unknown and SHALL NOT make the climate eligible for boiler demand.

#### Scenario: Climate action cannot be simulated
- **GIVEN** a climate in `VThermHvacMode_HEAT` provides no `hvac_action` and neither device nor thermostat has a usable target and current temperature pair
- **WHEN** the action and boiler eligibility are evaluated
- **THEN** the climate's effective action is unknown and it is not included in `devices_calling_for_boiler`

### Requirement: Aggregate observed HVAC actions
Except during sleep and recalibration, the thermostat SHALL aggregate effective actions by priority: `HEATING` and `COOLING` conflict and precede nonthermal actions; without them, one of `FAN`, `DRYING`, or `DEFROSTING` precedes `IDLE`, which precedes `OFF`. Multiple different actions from that nonthermal set conflict. The thermostat SHALL ignore unknown actions; a conflict or no known actions SHALL yield unknown. The thermostat SHALL normalize `HVACAction.PREHEATING` to `HVACAction.HEATING`.

#### Scenario: Heating and idle
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.IDLE`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Preheating aggregates as heating
- **GIVEN** an underlying action is `HVACAction.PREHEATING`
- **WHEN** the thermostat aggregates its actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Heating and cooling conflict
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.COOLING`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Heating and unknown
- **GIVEN** one underlying action is `HVACAction.HEATING` and another is unknown
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Thermal action and fan
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.FAN`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.HEATING`

#### Scenario: Fan and drying conflict
- **GIVEN** two underlying actions are `HVACAction.FAN` and `HVACAction.DRYING`, with no thermal action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Defrosting and fan conflict
- **GIVEN** two underlying actions are `HVACAction.DEFROSTING` and `HVACAction.FAN`, with no heating or cooling action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

#### Scenario: Fan and idle
- **GIVEN** two underlying actions are `HVACAction.FAN` and `HVACAction.IDLE`, with no thermal action
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.FAN`

#### Scenario: All known actions are off
- **GIVEN** every known underlying action is `HVACAction.OFF`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.OFF`

#### Scenario: Thermostat requests heat but underlying climates are off
- **GIVEN** a setpoint-controlled thermostat in `VThermHvacMode_HEAT` whose underlying climates are all known to be in `VThermHvacMode_OFF`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is `HVACAction.OFF`, not `HVACAction.IDLE`

#### Scenario: No action is known
- **GIVEN** all underlying actions are unknown
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` is unknown

### Requirement: Publish unknown HVAC action
When the thermostat's aggregated action is unknown, its `hvac_action` property SHALL return `None`, so Home Assistant does not publish an `hvac_action` state attribute.

#### Scenario: Conflicting actions are not published
- **GIVEN** two underlying actions are `HVACAction.HEATING` and `HVACAction.COOLING`
- **WHEN** the thermostat aggregates their actions
- **THEN** its `hvac_action` property returns `None` and Home Assistant does not publish an `hvac_action` state attribute

## MODIFIED Requirements

### Requirement: Fan, swing, humidity, and action forwarding
An `over_climate` thermostat SHALL mirror supported features, fan modes, swing modes, and auxiliary heat capabilities from its first underlying climate, forward fan/swing/humidity/aux-heat commands to all underlying climates (throttling fan commands within 2 seconds of a prior command), and derive `hvac_action` from normalized underlying actions using the specified aggregation and simulation rules.

#### Scenario: Fan command propagated to all underlying climates
- **GIVEN** an `over_climate` thermostat controlling two underlying climate entities
- **WHEN** a user sets `fan_mode` to `high`
- **THEN** both underlying climate entities receive the `set_fan_mode` command for `high`

#### Scenario: Simulated HVAC action when underlying omits hvac_action
- **GIVEN** an underlying climate in `VThermHvacMode_HEAT` whose state omits `hvac_action` while its target temperature exceeds its current temperature
- **WHEN** the thermostat computes its effective `hvac_action`
- **THEN** the thermostat reports `HVACAction.HEATING`

#### Scenario: Off thermostat still reports observed underlying heating
- **GIVEN** a thermostat in `VThermHvacMode_OFF` with an underlying climate in `VThermHvacMode_HEAT` reporting `HVACAction.HEATING`
- **WHEN** the thermostat computes its effective `hvac_action`
- **THEN** it reports `HVACAction.HEATING` without contributing to boiler demand
