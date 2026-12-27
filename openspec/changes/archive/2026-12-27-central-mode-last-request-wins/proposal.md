# Proposal

## Why

Changing the central mode currently propagates to VTherms sequentially and keeps the `select_option` call pending until every thermostat finishes. This can make the central mode selector remain on its old value for several seconds. A request arriving during an unfinished propagation must also be retained and applied as the final state.

## What Changes

- Publish a valid central mode in the selector immediately.
- Propagate central mode changes to all opted-in VTherms concurrently.
- Treat concurrent requests as last-request-wins: the most recent requested mode remains authoritative.
- Prevent stale propagation results from replacing the most recent central mode.
- Preserve propagation for every request at least until the latest request is known; no change request is rejected merely because another propagation is unfinished.
- Isolate a failing VTherm so it does not prevent notification of the remaining VTherms.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `central-mode-and-boiler`: the centralized control-mode requirement gains immediate selector acceptance, concurrent propagation, and last-request-wins behavior.

## Impact

- `custom_components/versatile_thermostat/select.py`
- `custom_components/versatile_thermostat/vtherm_central_api.py`
- `tests/test_central_mode.py`
- `tests/test_climate_deprecations.py`
