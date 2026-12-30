## Why

In safety mode a proportional thermostat drives its underlyings with `safety_default_on_percent`, but the power percentage, the mean cycle power and the energy counter keep reporting the demand calculated by the algorithm. The history then overstates the heating applied during the whole safety period.

## What Changes

- Report the applied `on_percent` (safety override and `max_on_percent` limit included) in the `power_percent` attribute, the power percentage sensor and `mean_cycle_power`.
- Accumulate energy from that applied value.
- Keep `calculated_on_percent` as the raw algorithm demand.

## Capabilities

### Modified Capabilities

- `safety-and-protections` defines the power and energy reported while safety mode is active.

## Impact

Proportional thermostats (`over_switch`, `over_valve`, `over_climate` with direct valve control) in safety mode. No configuration, migration or plugin API changes.
