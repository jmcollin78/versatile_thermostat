## Context

The thermostat's effective `on_percent` already applies the safety override and the `max_on_percent` limit, and the underlyings are commanded from it. The power percentage, the power percentage sensor and `mean_cycle_power` read the algorithm's `on_percent` instead, and energy accumulation is derived from `mean_cycle_power`.

## Decisions

The three readers use the thermostat's effective `on_percent`, so the reported power and the commanded power come from one source. Energy follows automatically through `mean_cycle_power`. The raw demand stays available as `calculated_on_percent` for diagnostics and for the safety entry check, which compares the calculated demand with `safety_min_on_percent`.

## Verification

A regression test puts an `over_valve` thermostat in safety mode with a calculated demand different from the safety default and checks the valve command, `power_percent`, the power percentage sensor, `mean_cycle_power` and the energy added for one cycle.
