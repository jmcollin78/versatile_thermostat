# Design

## Context

See `proposal.md` for motivation and the change specs for required behavior. `BaseThermostat` currently derives activity from underlying entities; `ThermostatOverClimate` aggregates climate actions; direct-valve thermostats override activity and action behavior. The central boiler sensors currently count `device_actives` and sum mean cycle power, while power management also uses `is_device_active`. These consumers therefore need distinct inputs once observation and boiler eligibility are separated.

Keep implementation in the owning thermostat classes and existing central/power managers. The `is_device_active` property is part of the public thermostat runtime interface, so preserve its name and type while clarifying its observed-activity meaning. Do not add a new plugin contract or configuration option for boiler eligibility.

## Goals / Non-Goals

**Goals:**
- Provide one observed-activity view and one boiler-eligibility view, with list/boolean consistency.
- Make central boiler count and power use eligibility, including recalculation when eligibility changes without a change to observed activity or displayed power.
- Keep sleep, recalibration, and zero-demand behavior consistent across action reporting, central demand, and power management.
- Keep state evaluation local to the thermostat and inexpensive for Home Assistant's event loop.

**Non-Goals:**
- Change over-switch or over-valve behavior beyond what the specs explicitly require for central consumers.
- Add configuration or persisted-state migrations, new dependencies, or a new plugin-facing eligibility API.
- Remove or alter the existing support for `VThermHvacMode_AUTO`.

## Decisions

1. **Keep observed activity separate from boiler eligibility.** `device_actives` and `is_device_active` represent known underlying activity only. Add `devices_calling_for_boiler` and `is_calling_for_boiler` as a separate core state view; each boolean is derived from whether its corresponding list is nonempty. Preserve the existing runtime-interface signature for `is_device_active`; expose the new boiler fields as thermostat state attributes for consumers that need them.

2. **Normalize climate observations before calculating the two views.** Treat a known climate mode of `OFF` as action `OFF` and inactive, regardless of a contradictory reported action. Normalize `PREHEATING` to `HEATING`; treat `DEFROSTING` as observed activity but not boiler eligibility. For other known modes, only known non-idle/non-off effective actions establish observed activity. Simulate a missing action only when a usable temperature pair exists; otherwise keep it unknown. Determine boiler eligibility from the effective thermostat mode and thermal actions, not from observed activity. Aggregate actions using the priority and conflict rules in the change specs; unknown actions are ignored, and an unresolved result is returned as `None`.

3. **Evaluate direct-valve state per valve/climate pair.** Determine observed valve activity from its known opening and configured closed-position limit, independent of thermostat mode and climate action. Determine boiler eligibility separately using the effective thermostat mode, positive calculated thermal demand, and that valve's paired climate mode. Estimate action from the paired climate mode and the configured heating/cooling direction; an unknown climate direction remains unknown. Sleep and recalibration override the aggregate action to `OFF` and suppress boiler eligibility without hiding a reported-open valve from observed activity.

4. **Make central-boiler consumers react to eligibility state.** Count `devices_calling_for_boiler` for `over_climate` thermostats and retain existing counting for other types. For `over_climate`, contribute full mean cycle power only while the eligibility list is nonempty; leave displayed/calculated mean cycle power unchanged. Refresh count and power when eligibility changes even if the observed list or mean power does not. Keep direct-valve sleep and recalibration at zero central demand.

5. **Keep power-management exceptions explicit.** Exclude sleeping direct-valve thermostats from load shedding and estimated shedding gain even though their reported-open valves remain observed active. Allow only the underlying climate-mode command required to enter sleep to bypass the pre-activation budget refusal; leave ordinary activation checks unchanged.

Alternatives rejected: reusing `is_device_active` for boiler demand would preserve the conflation; hiding sleeping valves would lose observed state; scaling mean power by the number of eligible devices would conflict with the specified full-power contribution rule.

## Risks / Trade-offs

- **[Existing automations may interpret activity as a boiler call]** → Document the separate meanings and migration steps in every user-documentation language; call out the major-release behavior change.
- **[Eligibility changes may not alter existing sensor event filters]** → Trigger central sensor recalculation from the new eligibility state, and test changes with unchanged observed count and unchanged mean power.
- **[Underlying climate state may be unknown while a valve is open]** → Keep known valve observation, demand eligibility, and action direction independent as specified; test unknown/unavailable combinations.
- **[A power-check exception could admit unrelated commands]** → Scope the bypass to the sleep-entry command and cover both refusal and ordinary-activation cases with tests.

## Migration Plan

Release this as the breaking, major-release behavior described in the proposal. No stored configuration migration is needed: retain the existing activity attribute names and shape, but document that they represent observation; consumers that need boiler eligibility should use the new fields. Explain that an open reported valve is not proof of physical position or heat transfer. Roll back by reverting the release if downstream automations cannot be adapted; do not silently restore the conflated semantics behind a compatibility flag.
