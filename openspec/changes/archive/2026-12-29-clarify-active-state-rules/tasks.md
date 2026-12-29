# Tasks

## 1. Separating climate and direct-valve state

- [x] 1.1 Implement climate observation, effective-action normalization, boiler eligibility, and action aggregation; add focused cases for OFF, unavailable/unknown actions, thermal/nonthermal actions, and conflicts, and verify with `pytest -q tests/test_overclimate.py`.
- [x] 1.2 Implement direct-valve observed activity, per-pair boiler eligibility, action estimation, and sleep/recalibration overrides; cover threshold boundaries, mismatched pairs, zero demand, and unknown climate modes, and verify with `pytest -q tests/test_overclimate_valve.py`.
- [x] 1.3 Clarify the public `is_device_active` contract without changing its signature, publish the separate boiler-eligibility state, and update attribute/climate/valve/recalibration guidance in all five documentation languages plus the English API reference; verify backward compatibility with `pytest -q tests/test_backward_compatibility.py` and check language parity and links.

## 2. Aggregating central boiler demand

- [x] 2.1 Update central boiler device counting and power contribution for `over_climate`, including recalculation when eligibility changes independently of observed activity or mean power; verify with `pytest -q tests/test_central_boiler.py tests/test_central_boiler_startup.py`.
- [x] 2.2 Update central-boiler guidance in all five documentation languages to explain eligible-device counts and the full-power contribution rule; verify language parity and links.

## 3. Aligning power management with sleep

- [x] 3.1 Exclude sleeping direct-valve thermostats from load shedding and its estimated gain, and narrowly permit the command needed to enter sleep through the pre-activation check; verify with `pytest -q tests/test_central_power_manager.py tests/test_power.py`.
- [x] 3.2 Update power-management and breaking-change migration guidance in all five documentation languages and add the major-release note to `CHANGELOG.md`; verify language parity, links, and changelog format.

## 4. Integration verification

- [x] 4.1 Run the focused cross-area regression set (`pytest -q tests/test_overclimate.py tests/test_overclimate_valve.py tests/test_central_boiler.py tests/test_central_boiler_startup.py tests/test_central_power_manager.py tests/test_power.py tests/test_backward_compatibility.py`) and `openspec validate "clarify-active-state-rules"`; resolve any regressions or validation errors.
- [x] 4.2 Normalize `PREHEATING` to `HEATING`, preserve `DEFROSTING` as observed non-boiler activity, define mixed nonthermal aggregation, and update tests, user documentation, and runtime-flow memory.

## Workflow follow-up

- Archive the change after implementation and review are complete.
