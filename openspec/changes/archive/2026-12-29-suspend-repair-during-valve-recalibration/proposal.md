# Proposal

## Why

Periodic incorrect-state repair can undo the deliberately forced climate modes and valve positions during recalibration. As a result, a valve may not remain fully open for the requested delay, even though the recalibration sequence continues.

## What Changes

- Suspend incorrect-state repair for a direct-valve thermostat while its recalibration is active.
- Resume the existing repair behavior after the exclusive operation ends, without changing its configuration, startup delay, grace period, or cooldown policy.
- Preserve recalibration state reporting, boiler exclusion, normal state restoration, and unrelated protections.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `safety-and-protections`: Exclude active valve recalibration from incorrect-state repair and define how repair resumes.

## Impact

- Incorrect-state repair and the existing direct-valve recalibration lifecycle.
- Regression tests for repair, recalibration, and state restoration.
- No new configuration, service, migration, or `vtherm_api` contract is intended.
