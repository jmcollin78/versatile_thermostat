# Tasks

## 1. Repair cap

- [x] 1.1 Add the red regression test: the underlying returns to `heat` after each repair and reports `off` one second later, several times; the repair `set_hvac_mode` count stays at `MAX_MODE_REPAIR_ATTEMPTS` with a single "Giving up" warning. Verify it fails on the current code.
- [x] 1.2 Remove the three resets tied to "expected mode seen" in `_handle_climate_change` and `_repair`, add `MODE_REPAIR_STABLE_SEC` and `_last_mode_repair_at`, store the time when the repair `set_hvac_mode` is sent, and reset the counter and the warning flag before the cap test when the last repair is older than the window. Verify the test of 1.1 passes.
- [x] 1.3 Add a test for an isolated `off` more than 5 minutes after the last repair (repaired) and a test that a new `heat` or `cool` command from the thermostat resets the counter. Verify both pass.
- [x] 1.4 Adapt the existing cap test that checks the reset to the new rule without weakening it. Verify it passes.
- [x] 1.5 Check that a mutant resetting the counter whenever the expected mode is seen makes the test of 1.1 fail.

## 2. Verification

- [x] 2.1 Run `test_overclimate_restart_commands.py`, `test_overclimate.py`, `test_underlying_hooks.py`, `test_repair_incorrect_state_manager.py`, `test_inhibition.py` and `test_auto_regulation.py`, then the full suite once, and verify no new failure.
