# Proposal

## Why

When Home Assistant restarts while a window-off delay is pending, startup reconciliation can clear the previously detected open-window state immediately. This resumes heating before the configured `window_off_delay` has elapsed, so the delay should also be honored across restarts.

## What Changes

- Preserve the configured window-off delay when startup finds that a previously detected open window is now closed.
- Start the full configured off-delay after the window sensor becomes available; do not persist or reconstruct the remaining timer duration.
- Keep the existing immediate startup reconciliation for states that do not represent a pending open-to-closed transition.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `window-detection`: require a pending window-off delay to remain effective across a Home Assistant restart.

## Impact

- `FeatureWindowManager` startup restoration and sensor-state reconciliation.
- Window feature manager regression tests.
- Window feature user documentation in each supported documentation language.
