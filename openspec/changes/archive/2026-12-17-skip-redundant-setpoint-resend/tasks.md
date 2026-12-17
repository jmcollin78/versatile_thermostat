# Tasks

## 1. Read the reported setpoint

- [x] 1.1 Add a read of the setpoint reported by an underlying that handles range devices (both bounds) and a missing value, next to `underlying_target_temperature` in `underlyings.py`. Verify with unit tests: plain device, range device with equal bounds, range device with a different high bound, no reported value.

## 2. Skip the redundant resend in the repair

- [x] 2.1 In `UnderlyingClimate._repair`, read the pending-mode flag before clearing it, and return without sending when the device is available, in the expected mode, the mode was not pending, and the reported setpoint equals `clamp_sent_value` of the value to send. Verify with restart tests: setpoint already reported produces no climate command after the 2 s check.
- [x] 2.2 Report the skip to the plugins as already in place under the deferred operation. Verify with a test on the command report hook that the outcome is `ALREADY_IN_PLACE` and that no service call is made.
- [x] 2.3 Add tests for the cases that must still send: different reported setpoint, no reported setpoint, wrong mode (mode then setpoint, both blocking), mode still pending (setpoint carries the mode), range device with a different bound. Verify each fails when the skip is made unconditional.
- [x] 2.4 Add a test for a device that rounds the setpoint to its step (reported 23.5 after a 23.3 target with step 0.5: no command) and for a device whose reported value differs after rounding (one command, no second one at the next cycle). Verify they pass.
- [x] 2.5 Add a valve-regulation restart test: back to heat with an unchanged target sends one `set_temperature` carrying the mode at once, and the 2 s check sends nothing more. Verify it passes together with the existing restart and valve tests.

## 3. Documentation and regression

- [x] 3.1 Update the user documentation in each language that describes the 2 s resend, and `.agents/context/pitfalls.md` where the repair is described as unconditional, to describe the current behavior only. Verify with a search for the old wording in `documentation/` and `.agents/`, and with `python3 .agents/scripts/check_memory.py`.
- [x] 3.2 Run the targeted files (`test_overclimate_restart_commands.py`, `test_overclimate_restart_preservation.py`, `test_underlying_hooks.py`, `test_repair_incorrect_state_manager.py`, `test_overclimate.py`, `test_overclimate_valve.py`, `test_inhibition.py`, `test_set_temperature_hvac_mode.py`), then the full suite once, and verify no new failure.
