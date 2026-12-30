## Why

An `over_valve` thermostat can briefly close an open valve during startup or entry reload because the first demand calculation is still pending.

## What Changes

- Preserve the reported opening until demand is known.
- Apply a genuine zero demand and explicit shutdowns using the configured closing limits.

## Capabilities

### Modified Capabilities

- `valve-control` distinguishes pending demand from zero demand at startup.

## Impact

This affects `over_valve` initialization only. No configuration or plugin API changes are required.
