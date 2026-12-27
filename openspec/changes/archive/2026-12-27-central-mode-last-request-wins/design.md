# Design

## Context

The current selector sets `_attr_current_option` and then awaits a sequential notification in `VersatileThermostatAPI.notify_central_mode_change()`. The notification waits for `BaseThermostat.check_central_mode()` and `update_states()` for each VTherm in turn. The central mode therefore combines acknowledgement and downstream completion.

See `proposal.md` for motivation and `openspec/specs/central-mode-and-boiler/spec.md` for the current centralized control contract.

## Goals / Non-Goals

**Goals:**

- Publish accepted central modes immediately.
- Start VTherm updates concurrently.
- Ensure the latest request is authoritative across overlapping requests.
- Keep existing opted-in/opted-out behavior unchanged.
- Make individual VTherm failures non-blocking for other notifications.

**Non-Goals:**

- Cancellation or rejection of a valid central mode selected while propagation is pending.
- Guaranteed acknowledgement from slow underlying entities before the selector updates.
- Changes to the central boiler or thermostat mode calculation rules.

## Decisions

### Immediate acknowledgement in the selector

`CentralModeSelect.async_select_option()` updates `_attr_current_option`, publishes the entity state, and schedules central mode propagation without awaiting it. The synchronous Home Assistant API continues scheduling the asynchronous method as before.

An invalid option remains ignored. Selecting the current option remains a no-op.

### Concurrent propagation

`VersatileThermostatAPI.notify_central_mode_change()` discovers opted-in VTherms and starts their `check_central_mode()` calls in a single concurrent operation. Existing foreign entity filtering remains unchanged.

The implementation uses exception isolation so one failing or slow VTherm does not prevent discovery or completion of other notifications.

### Last-request-wins generation

The API tracks a monotonically increasing request generation and the latest selected mode. Each propagation captures those values.

If a newer request arrives before propagation completes, the older propagation becomes stale. At completion, the API compares its generation with the latest generation and runs the latest propagation again if needed. This reconciliation continues until a propagation observes that it represents the latest mode.

This strategy preserves every request as a coalesced update: the selector accepts all valid requests, but intermediate requests are not allowed to become the final state after a newer request.

### Alternatives considered

- Sequential propagation: rejected because it directly causes cumulative latency.
- Queueing every request: rejected because it could delay the latest request behind slow intermediates and grey the selector longer.
- Rejecting a request while propagation is pending: rejected because it conflicts with last-request-wins and loses a valid user action.
- Cancelling underlying commands: rejected because VTherm command APIs do not provide a safe generic cancellation mechanism and stale command suppression is already state-dependent.

## Risks / Trade-offs

- [Concurrent Zigbee load] → Mitigation: first implementation uses the existing per-VTherm update logic and only starts those updates concurrently; no additional underlying fan-out is introduced.
- [Stale propagation finishes late] → Mitigation: generation comparison and latest-mode reconciliation prevent stale final state.
- [A VTherm never returns] → Mitigation: exception isolation and `gather(..., return_exceptions=True)` prevent a failure or exception from blocking other notifications; operational timeout behavior remains unchanged unless covered by existing entity logic.
- [Tests observe asynchronous state] → Mitigation: add focused tests for scheduling and reconciliation and update existing central mode tests to wait for propagated tasks.

## Migration Plan

No configuration migration is required. Existing `_attr_current_option`, central mode values, and opt-in behavior remain unchanged.

Rollback is limited to restoring selector awaiting and sequential propagation, which has no data format or configuration impact.
