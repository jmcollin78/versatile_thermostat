# Proposal

## Why

Climate thermostats currently conflate observed underlying activity, eligibility for central boiler demand, and the reported `hvac_action`. Direct valve control can consequently expose contradictory indicators and cannot reliably distinguish an open valve from a request for the central system.

## State concepts

| Concept | Meaning |
| --- | --- |
| `device_actives` and `is_device_active` | Underlying devices reported active, independently of thermostat mode and boiler demand. `is_device_active` is true exactly when `device_actives` is nonempty. |
| `devices_calling_for_boiler` and `is_calling_for_boiler` | Underlying devices eligible to contribute to central boiler demand under the thermostat type's rules. `is_calling_for_boiler` is true exactly when the list is nonempty. |
| `hvac_action` | The best available representation of underlying activity, with explicit exceptions for `VThermHvacMode_SLEEP` and valve recalibration. |

Eligibility does not mean that the thermostat participates in central boiler control or that the boiler is on. The existing heating and cooling eligibility rules both remain in scope.

Modes use `VThermHvacMode_*` names, including the internal `VThermHvacMode_SLEEP`; actions use Home Assistant `HVACAction.*` names. An unknown action is not an `HVACAction` value.

Normalize `HVACAction.PREHEATING` to `HVACAction.HEATING` for activity, aggregation, and boiler eligibility. Treat `HVACAction.DEFROSTING` as known observed activity without boiler eligibility. When no heating or cooling action is present, multiple different actions among `FAN`, `DRYING`, and `DEFROSTING` produce an unknown aggregate action.

A thermostat may report an observed or estimated action that differs from its requested mode. Home Assistant cards and automations can use these values independently; migration guidance must explain this distinction and the possibility of a confusing display.

Reported activity is not necessarily a physical measurement. In particular, a reported valve opening does not prove its physical position or heat transfer. In `VThermHvacMode_SLEEP`, a reported-open direct valve remains active in `device_actives`, but makes no contribution to boiler demand and the thermostat reports `HVACAction.OFF`.

For direct valve regulation, a valve reported open remains observed active when the calculated thermal demand is zero, but it does not contribute to central boiler demand.

## What Changes

- Define observed activity and eligibility for boiler demand separately for climate thermostats, their underlying climates, and directly controlled valves.
- Keep `device_actives` and `is_device_active` for observed activity; introduce `devices_calling_for_boiler` and `is_calling_for_boiler` for eligible devices.
- Define valve thresholds, climate-mode and unavailable-state handling, per-pair evaluation, sleep and recalibration behavior, and HVAC action aggregation.
- Count calling underlyings rather than all observed-active underlyings for central boiler demand.
- Exclude sleeping valve thermostats from electrical load shedding and permit the underlying climate command needed to enter sleep.
- **BREAKING**: The meaning of existing activity attributes and the inputs to central control change, including the visibility of open valves during sleep. Existing consumers and automations require migration guidance, and the change targets a major release.
- Preserve the current support for `VThermHvacMode_AUTO`; any prohibition of automatic modes is outside this change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `climate-control-and-self-regulation`: Define observed climate activity, boiler demand eligibility, and action aggregation.
- `valve-control`: Define direct-valve activity, paired climate and valve eligibility, action estimation, sleep, and recalibration behavior.
- `central-mode-and-boiler`: Aggregate eligible devices for central control.
- `power-management`: Exclude sleeping valve thermostats from load shedding and protect sleep entry from power-budget refusal.

## Impact

- Climate and direct-valve thermostat state attributes, underlying state interpretation, and central boiler demand.
- Electrical load shedding for valve thermostats in sleep mode.
- Consumers of existing activity attributes and any public plugin contracts that expose the affected state.
- User documentation, migration guidance, and tests for the revised behaviors.
