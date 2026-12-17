# Tasks

## 1. Restart tests

- [ ] 1.1 In `tests/test_overclimate_restart_commands.py`, add a minimal fake auto-start/stop manager and its factory, and register the factory under `CONF_AUTO_START_STOP_STABLE_NAME` before the thermostat is created in `started_vtherm`. Verify with `started_vtherm` returning a thermostat whose `auto_start_stop_manager` is the fake.
- [ ] 1.2 Rewrite `auto_stop_then_auto_start` to drive the fake's `want_stop` instead of patching `refresh_state`. Verify that `test_auto_start_sends_a_single_combined_command` and `test_device_left_off_after_restart_is_repaired` pass for heat and cool, with their assertions unchanged.
- [ ] 1.3 Verify the other tests of the file still pass, including the ones that use `started_vtherm` without an auto-stop.

## 2. Auto-regulation test

- [ ] 2.1 In `tests/test_auto_regulation.py::test_over_climate_no_set_temperature_in_fan_only_or_dry`, replace the last two assertions with: no separate `set_hvac_mode`, and a `set_temperature` whose data contain `hvac_mode` equal to `str(VThermHvacMode_COOL)`. Verify that the old assertion fails and the new one passes for `fan_only` and `dry`.
- [ ] 2.2 Verify that removing the `fan_only`/`dry` block of `UnderlyingClimate.set_temperature` (on a scratch copy only) makes this test fail, and that the other tests of the file pass.

## 3. Whole suite

- [ ] 3.1 Run the two test files, then the full suite once, and verify there is no failing test.
