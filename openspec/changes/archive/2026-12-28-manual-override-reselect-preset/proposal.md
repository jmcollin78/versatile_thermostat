# Proposal

## Why

During a manual override, selecting the preset that was active before the override cancels the timer but does not apply that preset (#2422). The thermostat keeps the manual temperature with preset `none`, and nothing restores the preset later. Selecting a different preset works as documented.

## What Changes

- Selecting any supported preset during a manual override applies that preset and its temperature, even when it is the same as the desired preset.
- The override ends without a later revert, as before.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `timed-presets`: adds a requirement that selecting a preset during a manual override applies the selected preset, including the preset that was active before the override.

## Impact

- `custom_components/versatile_thermostat/feature_timed_preset_manager.py`
- `tests/test_manual_override.py`
- No configuration, event or storage changes. The user documentation already describes this behaviour.
