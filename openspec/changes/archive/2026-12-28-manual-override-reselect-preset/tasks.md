# Tasks

## 1. Specification

- [x] 1.1 Add a requirement to `timed-presets` stating that the selected preset applies even when it is the desired preset.

## 2. Implementation and tests

- [x] 2.1 Add a regression test to `tests/test_manual_override.py` for reselecting the preset that was active before the override.
- [x] 2.2 Mark the requested state as changed in `FeatureTimedPresetManager.cancel_manual_override_without_revert`.
- [x] 2.3 Run the manual override, timed preset and temperature tests.
- [x] 2.4 Validate the OpenSpec change and archive it.
