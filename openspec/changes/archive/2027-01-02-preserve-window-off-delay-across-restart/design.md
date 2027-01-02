# Design

## Context

See `proposal.md` for the motivation and `specs/window-detection/spec.md` for the required behavior. The window manager currently initializes its sensor state as unknown, restores the bypass flag from the previous thermostat state, and directly synchronizes the configured window sensor during startup refresh. Normal sensor transitions use delayed observation logic.

## Goals / Non-Goals

**Goals:**
- Preserve an already-detected open-window state across startup only when needed to enforce a pending close delay.
- Reuse the existing delayed-observation behavior and its cancellation rules.
- Leave immediate startup synchronization unchanged for other sensor states.

**Non-Goals:**
- Persist timer handles, timestamps, or remaining delay duration.
- Change window-open delay, automatic window detection, or bypass behavior.

## Decisions

- Restore the previously published window state from the thermostat's saved `window_manager` attributes, and use a restored `on` state as evidence that startup may be completing an open-to-closed transition.
- When the sensor first reports an available `off` state after restart, keep that restored open state and use the configured full `window_off_delay`. Sensor changes or unavailability continue to invalidate the pending observation through the existing timer-generation mechanism.
- Prevent startup refresh from applying that specific restored `on` to current `off` transition immediately. Other startup reconciliation keeps its current behavior.
- Do not persist an exact timer deadline. Home Assistant sensor `last_changed` does not provide a reliable pre-restart close time, while restarting the full delay is a small, conservative rule and matches the reported expectation.

## Risks / Trade-offs

- Repeated restarts can extend the time before heating resumes beyond one `window_off_delay` → the full delay after restart is intentional and prevents heating from resuming early.
- A previously detected `on` state can be stale → the current sensor remains authoritative; if it reports `on`, the open state is retained, and if it reports available `off`, the configured delay begins.

## Migration Plan

No configuration migration is required. Existing saved window-manager attributes are used; installations without a saved detected-open state keep the existing startup synchronization behavior.
