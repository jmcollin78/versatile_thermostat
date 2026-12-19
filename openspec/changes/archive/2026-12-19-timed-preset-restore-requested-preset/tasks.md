# Tasks

## 1. Timed preset manager: stop owning the desired preset

- [x] 1.1 In `feature_timed_preset_manager.py`, rename `_original_preset` to `_manual_override_revert_preset` in `__init__`, `start_manual_override`, `_end_timed_preset`, `_reset_state`, `capture_runtime_state`, `restore_runtime_state` and `add_custom_attributes`, keeping the 8-wide runtime tuple shape. Verify: `grep -n "_original_preset" custom_components/versatile_thermostat/feature_timed_preset_manager.py` returns nothing.
- [x] 1.2 Delete the desired-preset writes of the timed preset: the capture in `set_timed_preset` (L186-188), the `requested_state.set_preset(preset)` in `_activate_timed_preset` (L247-249) and the one in `restore_state` (L130-132), each replaced by an English comment explaining why the effective preset is derived by `StateManager` and the desired preset belongs to the user. Verify: only `_end_timed_preset` writes `requested_state.set_preset`, and only for an override lineage.
- [x] 1.3 Make `_end_timed_preset` restore only an override lineage: `if not resume and override_revert_preset is not None`. Keep `force_changed()` and `update_states(force=True)` and keep `restored_preset` reading `requested_state.preset`. Verify: `pytest tests/test_timed_preset.py -k cancel` passes.
- [x] 1.4 In `set_timed_preset`, clear `_manual_override_revert_preset` together with `_is_manual_override` / `_resume_preset` / `_resume_end_time`, so a timed preset set during an override drops the lineage. Verify: new assertion in `tests/test_manual_override.py::test_set_timed_preset_replaces_manual_override` expects `None`.
- [x] 1.5 Add the `_reported_original_preset` property (revert target when set, else `requested_state.preset`) with a docstring stating it is a live prediction at start and a fact in the attributes; use it in the `start` event and in `add_custom_attributes`, keeping the key names. Verify: `pytest tests/test_manual_override.py -k attributes` passes once updated.
- [x] 1.6 In `restore_state`, map the legacy `original_preset` attribute to `_manual_override_revert_preset` only when `is_manual_override` is true and ignore it otherwise, and delete the re-arming write. Verify: the new stale-legacy test of task 4.4 passes and `pytest tests/test_timed_preset.py -k restore` passes once updated.

## 2. State manager: keep the timed preset effective in every mode (#1933)

- [x] 2.1 In `state_manager.py::calculate_current_preset`, remove `and self._current_state.hvac_mode != VThermHvacMode_OFF` from the timed-preset branch and update the docstring to say the timed preset applies whatever the effective mode is, while overpowering, safety and frost central mode keep precedence. Verify: `pytest tests/test_state_manager.py -k calculate_current_preset` passes with the new `off` cases of task 4.2.
- [x] 2.2 Confirm no other file changed: `git --no-pager diff --stat` shows only `feature_timed_preset_manager.py`, `state_manager.py`, the two test files and the docs. Verify: read the command output.

## 3. Update the existing tests that assert the removed behaviour

- [x] 3.1 `tests/test_timed_preset.py`: turn the `set_preset` assertions into `assert_not_called()` in `test_timed_preset_manager_set_timed_preset`, `test_timed_preset_manager_cancel_timed_preset`, `test_restore_state_with_active_timed_preset` and `test_hold_blocks_expiration_until_last_release`; keep the `original_preset == ECO` assertion of the set test as a live read. Verify: `pytest tests/test_timed_preset.py` passes.
- [x] 3.2 `tests/test_manual_override.py`: rename `_original_preset` in the assertions, replace `requested_state.preset == NONE` after an override start by `requested_state.preset == COMFORT` plus `manager.timed_preset == NONE`, and make `test_manual_override_over_timed_preset_resumes` assert the resume does not write the desired preset. Verify: `pytest tests/test_manual_override.py` passes.
- [x] 3.3 Confirm the unchanged suites stay green: `pytest tests/test_external_runtime_contracts.py tests/test_unrecorded_attributes.py tests/test_auto_start_stop.py`. Verify: the command passes without edits to those files.

## 4. New tests that must fail on `main` and pass after the change

- [x] 4.1 End-to-end `over_switch`, desired `eco`, `set_timed_preset("comfort", 30)`, then `async_set_preset_mode("boost")`, then forced expiry: `requested_state.preset` and the effective preset are both `boost`; a second test does the same with `cancel_timed_preset` and asserts `cause: "cancelled"`. Verify: both fail on `main` (`git stash` the source changes) and pass after.
- [x] 4.2 Unit `StateManager.calculate_current_preset` with the effective HVAC mode `off`: returns the timed preset when one is active and the desired preset otherwise. Verify: `pytest tests/test_state_manager.py -k calculate_current_preset`.
- [x] 4.3 Desired preset preserved: after `set_timed_preset("comfort", 30)` on a desired `eco`, `requested_state.preset` is still `eco` while the effective preset is `comfort`. Verify: the test fails on `main` and passes after.
- [x] 4.4 #1933 non-regression, using the `FakeAutoStartStopManager` harness of `tests/test_auto_start_stop.py`: effective HVAC mode forced to `off`, `set_timed_preset("comfort", 30)`, auto-stop released - the effective preset is `comfort` and `target_temperature` is the `comfort` temperature without a new call. Verify: the test passes and would fail if the `state_manager` guard removal of task 2.1 were reverted.
- [x] 4.5 Restart during a plain timed preset with a legacy `original_preset` attribute: after `restore_state` and `refresh_state`, the end applies the desired preset, never the legacy snapshot. Verify: the test fails on `main` and passes after.
- [x] 4.6 Manual override with `manual_override_duration_min = 0` during a timed preset: the manual target change leaves `requested_state.preset == none` and the end applies `none`. Verify: the test passes and documents the asymmetry with a positive duration.

## 5. Documentation and release

- [x] 5.1 Update `documentation/{en,fr,de,cs,pl}/feature-timed-preset.md` and `documentation/{en,fr,de,cs,pl}/reference.md` for `original_preset` (the preset applied at the end, i.e. the desired preset), `restored_preset` and the cancellation wording. Verify: no remaining sentence says the preset selected before the timed preset is restored.
- [x] 5.2 Add the CHANGELOG entry stating the behavioural break for automations relying on the pre-timer preset coming back. Verify: the entry names #2384 and the replaced behaviour.
- [x] 5.3 Run the full suite and record the result: `pytest tests/ -q`. Verify: no new failure compared with the baseline recorded before the change.
