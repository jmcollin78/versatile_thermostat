# Design

## Context

The direct-valve recalibration task owns an exclusive-operation lock while it commands the underlying climates and valves. The periodic control path independently calls `FeatureRepairIncorrectStateManager.check_and_repair`, which compares these deliberate commands against the thermostat's off-state expectations. The existing external-demand admission property reflects the exclusive operation but describes a different concern.

## Goals / Non-Goals

**Goals:**

- Prevent incorrect-state repair from interfering with the entire recalibration sequence and its state restoration.
- Preserve the existing repair counters and timing rules when a check is suspended.
- Keep other thermostats and unrelated protections unchanged.

**Non-Goals:**

- Disable all periodic control, window, power, safety, inhibition, or plugin processing.
- Change recalibration durations, valve limits, services, or boiler eligibility.
- Add a configuration option or extract the existing core behavior to a plugin.

## Decisions

### Coordinate repair with the exclusive operation

Expose or reuse a semantically appropriate core-only indication of the existing exclusive operation, and check repair admission inside the repair manager before readiness/cooldown bookkeeping and before dispatching repairs. The direct-valve thermostat's existing operation lifecycle remains the source of truth; do not infer recalibration from the thermostat being `off`. Keep the existing external-demand contract compatible and do not add a `vtherm_api` dependency for this internal interaction.

Account for a repair already in flight when recalibration starts: coordinate the boundary so it cannot overwrite a recalibration command. Recheck admission between underlying repairs, including after an awaited repair. Prefer existing lifecycle coordination; add the smallest synchronization needed if the existing lock alone cannot ensure this invariant.

Climate mode and setpoint correction can also run from a delayed callback independently of the periodic repair manager. Coordinate this callback with the same boundary, including callbacks already executing when recalibration starts. A callback deferred by recalibration must re-evaluate the current expected state afterwards; normal startup correction remains available outside the exclusive operation.

Alternatives rejected: disabling `repair_incorrect_state` changes user configuration; suppressing the whole control cycle disables unrelated protection and plugin processing; changing the expected valve position would conflate recalibration commands with normal regulation.

### Resume using normal repair policy

Suspended checks do not increment, reset, or consume consecutive-repair and cooldown counters. Once restoration completes, future checks use the existing readiness delay, grace period, and cooldown rules; do not force a new repair merely because recalibration ended. Ensure cancellation or failure releases any coordination and does not leave repair permanently suspended.

## Risks / Trade-offs

- **Concurrent control and recalibration** → Exercise both an already-running repair and a control cycle during each forced phase with deterministic asynchronous gates; do not rely on timing sleeps.
- **Unrelated protections suppressed** → Scope the admission check to incorrect-state repair only and verify normal repair on other thermostat types and after restoration.
- **State publication and boiler demand regressions** → Keep the existing activity/boiler tests and verify open valves remain observable while boiler demand stays absent during recalibration.
- **Physical device behavior** → Tests and reported opening states establish commands and observed states, not actual mechanical position.

## Migration Plan

No persisted data or API migration is required. Deploy with the integration update and roll back by restoring the prior version.
