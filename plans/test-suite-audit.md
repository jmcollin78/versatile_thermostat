# Test suite simplification audit

## Status and scope

This first-pass classification covers every collected definition in
`tests/test*.py`. Each has one recommended action in the complete matrix below;
the tasks identify the reasons, stronger covering tests and behaviours to
preserve. Recommendations are not approval to remove tests: revalidate
equivalence when implementing them. A file name, test count or length alone
does not establish redundancy, correctness or coverage.

The assessment combines source review of test bodies and assertions, comparison
with current code and requirements for identified issues, the measured suite
run and targeted coverage comparisons. KEEP is a conservative recommendation
for this simplification pass, not a proof that a test can never be improved.

## Baseline execution and coverage

The default suite was run in a local Python 3.14 Linux container with the
repository mounted read-only and the optional follow-device plugin available:
**1,683 passed, 20 skipped** in 100.08 seconds. The default run does not enable
the opt-in scientific cases. The read-only mount produced a pytest cache-write
warning; no test failed.

Coverage was measured for `custom_components.versatile_thermostat` with
`coverage.py` branch measurement:

| Metric | Covered | Total | Coverage |
|---|---:|---:|---:|
| Executable statements | 12,181 | 13,292 | 91.6% |
| Branch destinations | 3,365 | 4,088 | 82.3% |

A second run with per-test coverage contexts passed 1,683 cases and skipped
20, taking 148.03 seconds under instrumentation. Parameter cases of a test
function share a context. In that run, all measured product-code arcs of
`test_pi_algorithm_light` were also executed by `test_pi_algorithm_basics`;
the same was true of `test_without_modifier_mode_is_sent_first` relative to
`test_unconfigured_manager_flow_is_unchanged`. This supports, but does not by
itself prove, the two deletion proposals below. The inhibition startup pair
exercised the same 1,220 measured product-code arcs in a separate targeted
two-test run; their per-test contexts differed in the full run, where
asynchronous activity can also affect attribution.

The slowest instrumented call was `test_update_central_boiler_state_multiple`
at 4.05 seconds; the next was
`test_central_boiler_excludes_offline_climate` at 1.75 seconds. Instrumented
durations are useful for prioritization, not a CI performance baseline.

The following relatively large modules are useful starting points for reviewing
missing branches. Percentages describe the measured run, not the importance of
an uncovered branch.

| Module | Statements | Branches |
|---|---:|---:|
| [`config_flow.py`](../custom_components/versatile_thermostat/config_flow.py) | 415 / 605 (68.6%) | 175 / 280 (62.5%) |
| [`prop_handler_tpi.py`](../custom_components/versatile_thermostat/prop_handler_tpi.py) | 232 / 258 (89.9%) | 60 / 88 (68.2%) |
| [`thermostat_valve.py`](../custom_components/versatile_thermostat/thermostat_valve.py) | 184 / 207 (88.9%) | 36 / 52 (69.2%) |
| [`llm/__init__.py`](../custom_components/versatile_thermostat/llm/__init__.py) | 356 / 437 (81.5%) | 84 / 116 (72.4%) |
| [`tpi_history.py`](../custom_components/versatile_thermostat/tpi_history.py) | 159 / 186 (85.5%) | 59 / 80 (73.8%) |

Run the equivalent measurement in an environment with the project's test
dependencies and optional plugin available:

```sh
coverage run --branch --source=custom_components.versatile_thermostat -m pytest -q -p no:sugar --timeout=9 tests
coverage report
```

These are aggregate execution metrics, not a per-test coverage attribution or a
proof that the expected outcome is asserted. They are not a safe deletion
threshold and exclude the scientific executions skipped by this run.

### Coverage-guided additions

These are missing **executions in the measured run**, not proof that the
corresponding requirement is absent from every test or that all branch
combinations are reachable. Confirm each scenario against the current contract
and assert its externally visible result.

- [ ] Cover the real configuration validation paths in
  [`validate_input`](../custom_components/versatile_thermostat/config_flow.py#L195):
  unknown entity, conflicting window-detection methods, invalid virtual-switch
  command and invalid lock code. Verify the form-level error, not only the
  helper's return value.
- [ ] Cover valid and invalid virtual-switch command formats and command-list
  counts in
  [`check_vswitch_configuration`](../custom_components/versatile_thermostat/config_flow.py#L381),
  including a non-switch underlying that requires explicit on/off commands.
- [ ] Verify cleanup of disabled window, motion, power, presence and boiler
  fields in
  [`async_step_finalize`](../custom_components/versatile_thermostat/config_flow.py#L1158),
  while retaining configured values for enabled features.
- [ ] Exercise the TPI parameter service's locked, missing-algorithm,
  missing-entry and central-configuration refusal paths in
  [`service_set_tpi_parameters`](../custom_components/versatile_thermostat/prop_handler_tpi.py#L395),
  checking both the error or no-op and the absence of configuration writes.
- [ ] Exercise source-resolution refusals in
  [`resolve_sources`](../custom_components/versatile_thermostat/tpi_history.py#L70):
  missing temperature/heater history, missing required exclusion history,
  unsupported temperature unit and invalid cycle duration. Preserve explicit
  refusal rather than accepting fabricated zero history.
- [ ] Cover sleeping, off, first increment and subsequent increment in
  [`incremente_energy`](../custom_components/versatile_thermostat/thermostat_valve.py#L451),
  using a valve thermostat and asserting the energy value and state publication.
- [ ] Exercise the actual LLM tool handlers for setting
  [`temperature`](../custom_components/versatile_thermostat/llm/__init__.py#L734),
  [`preset`](../custom_components/versatile_thermostat/llm/__init__.py#L845)
  and [`HVAC mode`](../custom_components/versatile_thermostat/llm/__init__.py#L950).
  Their permission checks and input-boundary branches were not executed in the
  measured run. Verify authorized execution, refusal without control
  permission, unsupported values, and no service call on refusal.

The collection in the local Linux test environment produced **1,703 pytest
cases from 960 test definitions in 83 modules**. Parametrization accounts for
multiple cases per definition. Collection includes skipped cases; it does not
prove that a case passes or that its assertions check the intended behaviour.
The optional follow-device plugin was present for this collection. Different
Home Assistant versions and optional plugins can change the collected suite.

Static inspection found 328 definitions with a function-level parametrization
decorator and 113 definitions spanning at least 100 lines. Length includes the
function body, not its decorators. These are review indicators, not grounds for
deletion. A syntax-tree comparison found no identical complete test bodies;
this does not rule out semantic overlap.

## Decision rules

* **Delete:** identify the retained test and demonstrate that it checks the
  same inputs, preconditions, state transitions and observable results. Move
  any unique assertion first.
* **Rewrite:** retain useful behaviour but replace a cumbersome structure or
  consolidate repeated setup and execution. Preserve significant variations,
  failure diagnostics and independent regression cases.
* **Adapt:** make a small targeted change to improve an otherwise useful test.
* **Keep:** retain a focused, current test whose distinct behaviour and
  assertions have been inspected.

One test definition can yield many parameter cases. Reducing the number of
definitions or combining setup is not a reduction in behavioural coverage.
Conversely, an executed line or branch does not establish that its outcome is
asserted. Keep safety, migration, ordering, asynchronous cancellation,
unavailability, plugin-contract and scientific edge cases unless an equivalent
observable check is demonstrated.

## 1. Delete

- [x] **Delete `test_pi_algorithm_light`** in
  [`test_pi.py`](../tests/test_pi.py#L57), after retaining
  `test_pi_algorithm_basics` and verifying the equivalence in the target test
  environment. Both instantiate the same regulator parameters, start the
  common sequence with zero accumulated error and the same target, and check
  the same 14 subsequent input/output pairs. The basic test explicitly resets
  the accumulated error before that sequence; `set_target_temp` in the light
  test does not change it. The basic test additionally covers initialization
  and saturation. Both tests passed in the sampled run.
- [x] **Delete `test_without_modifier_mode_is_sent_first`** in
  [`test_setpoint_modifier.py`](../tests/test_setpoint_modifier.py#L292), if
  `test_unconfigured_manager_flow_is_unchanged` is retained. Both use the same
  unconfigured-manager setup; the retained test checks the complete
  mode-then-temperature command sequence and that neither adjustment hook runs.
- [x] **Delete `test_second_startup_without_api_call_does_not_restore_again`**
  in [`test_inhibition.py`](../tests/test_inhibition.py#L1643) if
  `test_second_startup_does_not_restore_again` is retained. Both use the same
  restored pending-stop state, repeat startup through `init_vtherm_links`, and
  assert no second stop; the retained test also checks the persisted completion
  flag and final physical switch state.
- [x] **Remove the duplicated OFF-to-ON parameter row** from
  [`test_motion_feature_manager_refresh`](../tests/test_motion.py#L28). Keep
  the ON-to-OFF row and all assertions for both distinct transitions.
- [x] **Remove duplicated pure assertions, not their surrounding tests:** the
  repeated `is_window_bypass` assertions in
  [`test_window_feature_manager.py`](../tests/test_window_feature_manager.py#L120)
  occur in `test_window_feature_manager_post_init`,
  `test_window_feature_manager_refresh_sensor_action_turn_off`,
  `test_window_feature_manager_refresh_sensor_action_frost_only`,
  `test_window_feature_manager_sensor_event_action_turn_off`, and
  `test_window_feature_manager_event_sensor_action_frost_only`. Also remove
  the repeated `off_sec == 180` in
  [`test_tpi_calculation`](../tests/test_tpi.py#L73). Do **not** remove repeated
  function calls merely because their assertions look identical: calls can
  advance regulator state, migration state, or retry counters.

## 2. Rewrite

- [x] **Run the realistic Auto TPI simulations once per scenario** in
  [`test_auto_tpi_realistic.py`](../tests/test_auto_tpi_realistic.py#L53).
  `test_auto_tpi_kint_does_not_collapse` and
  `test_auto_tpi_kext_converges` build the same room and execute the same
  simulation for each of the same four parameter sets, then assert different
  results. Share one run per set and retain both numeric bounds and their
  diagnostic messages. This would change eight simulation cases to four without
  dropping a scenario; both checks for one scenario passed in the sampled run.
- [x] **Consolidate the eco and frost window-action scenarios** in
  [`test_window.py`](../tests/test_window.py#L1594):
  `test_window_action_eco_temp` and `test_window_action_frost_temp` repeat the
  same initialization, temperature sequence and event checks with different
  action/expected target values. Parameterize or extract common setup while
  retaining each action, its distinct target, unchanged HVAC/preset state,
  heater commands, start/end events and restored target.
- [x] **Split and restore the skipped switch configuration scenario** in
  [`test_user_config_flow_over_switch`](../tests/test_config_flow.py#L145).
  It is permanently decorated `skip` and its comment reports interference with
  other tests. Identify the shared-state leak, replace the long all-features
  flow with focused checks, and run them both alone and with neighbouring tests.
  Preserve the distinct central-configuration and feature steps rather than
  merely deleting the skipped scenario.
- [x] **Simplify the climate-valve configuration flow** in
  [`test_user_config_flow_over_climate_valve`](../tests/test_config_flow.py#L924).
  Its 484-line function combines many flow steps and assertions; a nearby
  comment reports an isolation concern, but the skip is commented out. Split
  around independently observable configuration contracts, reuse setup, and
  verify the resulting tests both alone and alongside other flow tests.
- [x] **Replace manual exception handling** in
  [`test_wrong_tpi_parameters`](../tests/test_tpi.py#L246) with direct
  construction for the valid case and `pytest.raises(TypeError)` for the two
  invalid inputs. Preserve both validation cases; remove unnecessary HA and
  lingering-task fixtures only after confirming they are unused.
- [x] **Exercise actual delayed relay confirmation** in
  [`test_quick_off_on_before_the_relay_confirms_turns_the_relay_back_on`](../tests/test_issue_2269.py#L75).
  `SlowRelay.confirm()` reports the latest command, so the alleged late OFF
  confirmation can report the subsequent ON command instead. Model the
  specific pending OFF arriving late and preserve the keep-alive checks.
- [x] **Exercise each central power event and scheduled calculation** in
  [`test_central_power_manager.py`](../tests/test_central_power_manager.py#L607).
  `test_central_power_manager_power_event` and
  `test_central_power_manager_max_power_event` manually trigger immediate
  shedding, and the maximum-power case calls the power handler. Preserve
  invalid input, timing and each handler's reservation-reset behavior.
- [x] **Connect realized-power assertions to scheduler output** in
  [`test_auto_tpi_realized_power_integration`](../tests/test_auto_tpi.py#L520).
  The test supplies the expected power directly to `on_cycle_completed`; make
  completed scheduler cycles deliver it, retaining the forced-off, forced-on
  and capped-power cases.
- [x] **Isolate observations before initialization** in
  [`test_no_observation_before_initialization_nor_unconfigured`](../tests/test_external_runtime_contracts.py#L184).
  Assert that the pre-initialization period delivers no observation, while
  keeping the configured-manager delivery and unconfigured-manager checks.
- [x] **Exercise the actual removal path** in
  [`test_cycle_scheduler_cancel_on_remove`](../tests/test_reload_race_condition.py#L87).
  Direct cancellation does not prove thermostat removal shuts down pending tick
  and cycle-end handles. Keep separate coverage of direct cancellation.
- [x] **Drive inverted-switch transitions from temperature changes** in
  [`test_inverted_switch`](../tests/test_inverted_switch.py#L23). Establish the
  opposite initial state and advance the scheduler before asserting physical
  commands, instead of directly issuing the tested off command.
- [x] **Assert configured safety settings** in
  [`test_bug_64`](../tests/test_bugs.py#L95). Its current construction
  assertion cannot detect incorrect settings. Verify the intended historical
  zero-value scenario before adding a more specific regression assertion.
- [x] **Correct the forced valve resend scenario** in
  [`test_valve_sends_the_previous_setpoint_when_forced`](../tests/test_overclimate_valve.py#L1887):
  the cached setpoint is 20.5 and the requested setpoint 19.0, so the test
  does not check a duplicate. Resolve the intended force semantics and test
  equal values while retaining a changed-value case.
- [x] **Exercise the actual thermostat variants** in
  [`test_explicit_humidity_updates_and_invalid_states`](../tests/test_humidity.py#L42):
  its three type parameters currently select names on the same fake type.
  Preserve valid, invalid, unavailable, NaN and recovery cases.
- [x] **Enforce the intended exception** in
  [`test_tpi_services_not_allowed_on_over_climate`](../tests/test_tpi.py#L606).
  The parameter-service check currently permits normal return or
  `AttributeError`; verify the contract and require the expected validation
  error while retaining the distinct auto-TPI rejection.

## 3. Adapt

- [x] **Restore an energy-value assertion** in
  [`test_sensors_over_climate`](../tests/test_sensors.py#L371). The test sends
  heating/idle events, but the expected energy-value assertions are commented
  out; the remaining energy assertions check metadata only. Arrange the
  startup and event timestamps for the current synchronization behaviour, then
  assert a deterministic energy increment and its unit.
- [x] **Exercise actual presence transitions** in
  [`test_presence_feature_manager`](../tests/test_presence.py#L31). After
  `refresh_state`, the test sends the same parameterized state again, so its
  `new_changed` expression evaluates false for the listed inputs. Add explicit
  absent-to-present and present-to-absent event cases and assert the resulting
  notification and state, retaining unavailable, unknown and invalid states.
  The parameter `temp` is not used in the test body and can be removed.
- [x] **Use a fixed clock and cover rejected inputs** in
  [`test_ema_basics`](../tests/test_ema.py#L12). The calculation can use an
  explicit timezone and fixed aware timestamps instead of the HA fixture and
  wall clock. Preserve the existing numerical sequence and add focused checks
  for missing input and an older timestamp if these are required contracts.
- [x] **Make the simulation failure diagnostics conditional** in
  [`test_auto_tpi_convergence_simulation`](../tests/test_auto_tpi_simulation.py#L56).
  It prints a 50-cycle table on every run despite already asserting final
  coefficient ranges and room temperature. Preserve the different physical
  model and its convergence assertions; report selected history on failure
  rather than deleting it as a presumed duplicate of the realistic simulation.
- [x] **Make optional-plugin collection robust** in
  [`test_follow_device_changes_plugin.py`](../tests/test_follow_device_changes_plugin.py#L15).
  An empty plugin namespace satisfies the current `importorskip`, but importing
  `config_store` then fails collection. Check the actual required module or
  fixture availability and skip only when the optional plugin is absent;
  preserve real errors when an installed plugin is broken. This module-level
  adjustment affects `test_adopt_unloaded_legacy_switch`,
  `test_dedicated_entry_can_host_switch_without_global`,
  `test_switches_follow_plugin_configuration` and
  `test_off_is_followed_after_plugin_loads_late`.
- [x] **Isolate Auto TPI learning guards** in
  [`test_should_learn_disabled`](../tests/test_auto_tpi.py#L226),
  [`test_should_learn_power_saturation`](../tests/test_auto_tpi.py#L231), and
  `test_should_learn_continuous_disabled` in
  [`test_auto_tpi_continuous.py`](../tests/test_auto_tpi_continuous.py#L73).
  Set all other prerequisites to eligible values before checking the disabled
  or saturated case, and retain both 0% and 100% saturation.
- [x] **Exercise continuous-only indoor suppression through completed cycles**
  in
  [`test_perform_learning_continuous_kext_skips_indoor`](../tests/test_auto_tpi_continuous.py#L79).
  A direct `_perform_learning` call bypasses the multi-cycle indoor-learning
  window; assert unchanged Kint and counter with an otherwise eligible window.
- [x] **Assert successful advancement and the selected unit** in
  [`test_config_flow_main_power_unit_options_and_acceptance`](../tests/test_config_flow.py#L32).
  `FORM` alone also accepts a form containing validation errors; retain W, kW
  and the default case.
- [x] **Assert absence of unwanted commands** in the four parameterized
  `test_check_initial_state_underlying_switch`,
  `test_check_initial_state_underlying_valve`,
  `test_check_initial_state_underlying_climate` and
  `test_check_initial_state_underlying_climate_valve` scenarios in
  [`test_check_initial_state.py`](../tests/test_check_initial_state.py#L197).
  Preserve every configured state and mode combination.
- [x] **Check the claimed VTherm OFF path** in
  [`test_off_commanded_by_vtherm_honours_min_deactivation`](../tests/test_issue_2194.py#L109).
  Preserve the existing scheduled end-of-ON-phase scenario and add an actual
  OFF-command/restart sequence.
- [x] **Strengthen runtime-observation assertions** in
  [`test_external_runtime_contracts.py`](../tests/test_external_runtime_contracts.py):
  retain an old diagnostics snapshot in `test_underlying_diagnostics_copy_the_facts`;
  check one observation per changed mode/action in
  `test_observations_carry_delivered_values`; require a notification in
  `test_internal_fan_request_is_not_a_user_gesture` rather than relying on
  `all(...)` over a possibly empty sequence; and assert invalid raw values,
  including NaN, in `test_invalid_delivered_value_is_still_observed`.
- [x] **Guarantee teardown of shared modifier state** in
  [`test_calibration_modifier.py`](../tests/test_calibration_modifier.py#L177):
  `test_clamp_and_round` and `test_no_write_when_equal_to_the_current_offset`
  reset a shared result only after assertions. Retain all boundary and no-write
  cases while making teardown run after failures.
- [x] **Check for the claimed coroutine-warning absence** in
  [`test_coroutine_result_is_ignored`](../tests/test_setpoint_modifier.py#L195)
  as well as its existing fallback and log assertions.
- [x] **Strengthen safety and boundary checks** in
  [`test_tpi.py`](../tests/test_tpi.py#L330),
  [`test_tpi_valve_history.py`](../tests/test_tpi_valve_history.py#L214) and
  [`test_open_window_algo.py`](../tests/test_open_window_algo.py#L116): isolate
  threshold behavior from ordinary zero clamping in
  `test_prop_algorithm_thresholds`; require recovery for the linear physical
  model in `test_hydronic_model_mismatch_never_certifies_a_pair`; and test an
  older timestamp whose slope is not independently invalid in
  `test_open_window_algo_wrong`. Retain the existing mismatch and invalid-slope
  cases.
- [x] **Require stable convergence across several final cycles** in
  [`test_auto_tpi_convergence_simulation`](../tests/test_auto_tpi_simulation.py#L56),
  not only a single final temperature within 0.1 °C. Preserve its physical
  assumptions and coefficient bounds.
- [x] **Correct the conditional expected-state assertions** in
  [`test_window_feature_manager.py`](../tests/test_window_feature_manager.py#L350)
  for `test_window_feature_manager_sensor_event_action_turn_off` and
  `test_window_feature_manager_event_sensor_action_frost_only`: parenthesize
  the expected expression so the false case compares actual state rather than
  asserting the truthiness of the current state.
- [x] **Assert motion updates in both directions** in
  [`test_motion_feature_manager_refresh`](../tests/test_motion.py#L28) and
  [`test_motion_feature_manager_event`](../tests/test_motion.py#L140); the
  parameterized expected call count is currently unused.
- [x] **Assert physical heater reactivation** in
  [`test_window_bypass_reactivate`](../tests/test_window.py#L1168), retaining
  the mode, event and window-state checks.
- [x] **Execute the final retry callback** in
  [`test_humidity_manager_retries_at_most_three_times_and_cleans_up`](../tests/test_humidity.py#L252)
  and assert that no fourth retry is scheduled; preserve cancellation coverage.
- [x] **Check command payloads** in `test_entry_stop_is_sent_even_if_reported_off`
  and `test_valve_entry_stop_is_sent_even_if_reported_closed` in
  [`test_inhibition.py`](../tests/test_inhibition.py#L853): distinguish an
  actual OFF command from the right service name with an incorrect value.
- [x] **Check each underlying recipient** in `test_multiple_switchs` and
  `test_multiple_climates` in
  [`test_multiple_switch.py`](../tests/test_multiple_switch.py#L149); total
  mock call counts alone do not prove every device received a mode.
- [x] **Keep the simulated cycle active** in `test_one_switch_cycle` and
  `test_multiple_switchs` in
  [`test_multiple_switch.py`](../tests/test_multiple_switch.py#L87): return
  cancellation handles from the timer mock before verifying that a new demand
  waits for the current cycle.
- [x] **Assert the seed hook before clearing observations** in
  [`test_valve_hook_not_called_for_seed_nor_direct_number_write`](../tests/test_underlying_hooks.py#L423),
  and keep the separate direct-write check.
- [x] **Compare complete keep-alive call sequences** in
  [`test_switch_keep_alive.py`](../tests/test_switch_keep_alive.py#L184).
  In `test_switch_keep_alive_startup` and `test_switch_keep_alive`, an empty
  `assert_has_calls` cannot detect extra calls; preserve timer rearming.
- [x] **Check the correct local preset entity IDs** in the four central/local
  number scenarios `test_add_number_for_over_switch_use_central`,
  `test_add_number_for_over_switch_use_central_presets_and_restore`,
  `test_change_central_config_temperature` and
  `test_change_vtherm_temperature` in
  [`test_temp_number.py`](../tests/test_temp_number.py#L413), and include the
  intended legacy values in the relevant entry. Keep the existing restore and
  propagation matrix.
- [x] **Test overlapping recalibration requests before the background task
  acquires its lock** in
  [`test_recalibrate_concurrent_guard`](../tests/test_recalibrate_valves.py#L94).
  The current test covers only an already-held lock; the service checks the
  lock before the background coroutine acquires it. Verify the suspected race
  and preserve the already-locked case.
- [x] **Assert outgoing swing commands** in
  `test_over_climate_swing_horizontal_mode` and `test_over_climate_swing_mode`
  in [`test_swing_mode.py`](../tests/test_swing_mode.py#L27); checking cached
  mode alone cannot verify propagation to the underlying climate.
- [x] **Actually make the underlying unavailable** in
  [`test_bug_82`](../tests/test_overclimate.py#L315) before checking stale-data
  safety handling.
- [x] **Assert no command below the regulation threshold** in
  [`test_over_climate_regulation_limitations`](../tests/test_auto_regulation.py#L267),
  preserving above-threshold and period checks.
- [x] **Execute the deferred recalculation callback** in
  [`test_over_climate_valve_period_keeps_deferred_recalculate`](../tests/test_overclimate_valve.py#L1851)
  instead of directly calling `recalculate()`.
- [x] **Exercise the AC sleep/resume sequence from COOL** in
  [`test_over_valve_sleep_mode`](../tests/test_valve.py#L279), preserving the
  heating and opening-limit cases.
- [x] **Replace fixed boiler waits with bounded state waits** in
  [`test_update_central_boiler_state_multiple`](../tests/test_central_boiler.py#L461);
  retain all count, threshold, active-device and power transitions.
- [x] **Exercise absent or `None` central-mode configuration** in
  [`test_config_with_central_mode_none`](../tests/test_central_mode.py#L125)
  without losing coverage of the existing enabled-valve setup.
- [x] **Set the initial overpowering state explicitly** in
  [`test_power_feature_manager`](../tests/test_power.py#L51) for the intended
  recovery and still-overpowering rows; the existing rows duplicate inputs
  without asserting the transition.
- [x] **Fix tautological safety assertions** in
  [`test_safety.py`](../tests/test_safety.py#L60): compare percentages against
  an explicit expected-or-default value in
  `test_safety_feature_manager_post_init`, and replace `call_count >= 0` with
  assertions of the intended heater behavior in `test_security_feature` and
  `test_security_feature_back_on_percent`. Preserve all existing parameter
  cases, safety events and recovery checks.

## 4. Keep

- [ ] Keep both instance-isolation tests in
  [`test_tpi_class_isolation.py`](../tests/test_tpi_class_isolation.py#L14):
  one checks identification grid isolation and the other history source and
  inverse-switch isolation. They passed in the sampled run.
- [ ] Keep the three recorder-attribute checks in
  [`test_unrecorded_attributes.py`](../tests/test_unrecorded_attributes.py#L24):
  base exclusions, climate-specific exclusions, and semantic attributes that
  must remain recorded are distinct contracts. They passed in the sampled run.
- [ ] Keep the physical and refusal scenarios in
  [`test_tpi_identification_safety.py`](../tests/test_tpi_identification_safety.py#L174).
  The 16 scientific recovery cases vary both seed and physical scenario, and
  the refusal cases check separate failure conditions. Do not equate mocked
  optimizer checks with independent physical simulations. Scientific cases are
  opt-in; their collection does not imply they ran.
- [ ] Keep the schema rejection, acceptance, default and sanitization checks in
  [`test_issue_2346.py`](../tests/test_issue_2346.py#L52). They exercise
  distinct forms, invalid values and legacy input normalization; the HA flow
  integration case is a different layer from schema-level checks.
- [ ] Keep `test_llm_mode_invalid_yaml` in
  [`test_llm_mode.py`](../tests/test_llm_mode.py#L54): its parameter cases cover
  unsupported text and multiple invalid YAML types with an asserted validation
  error.
- [ ] Keep the lock and unlocked service checks
  `test_service_set_timed_preset_locked`,
  `test_service_cancel_timed_preset_success` and
  `test_service_cancel_timed_preset_locked` in
  [`test_timed_preset.py`](../tests/test_timed_preset.py#L324). They explicitly
  assert calls or non-calls to the manager, even though they have no Python
  `assert` statement.

## Execution checklist

- [ ] Before each proposed deletion, rerun the candidate and the named
  retained test, compare their preconditions and assertions, and transfer any
  distinct behaviour first. No number in the matrix is a deletion mandate.
- [ ] Map tests to the requirements and scenarios in `openspec/specs/`, and
  record missing scenarios separately. Review parametrized cases individually
  where they represent different boundaries, modes or error conditions.
- [ ] Measure per-test duration and per-test coverage attribution in a
  reproducible environment; review unasserted outputs and use targeted
  mutation checks for critical paths. Treat coverage as evidence of execution,
  not correctness.
- [ ] After each approved batch, run the affected tests first, then the
  appropriate broader suite, and compare the scenario matrix and measured
  execution time. Run the scientific suite separately when its behaviours are
  affected.

### Complete module inventory

Every definition has a recommendation in the complete matrix following this
inventory. `Long` counts definitions of at least 100 source lines; it does not
classify them as candidates automatically.

| Module in `tests/` | Definitions | Collected cases | Long |
|---|---:|---:|---:|
| `test_auto_fan_plugin_integration.py` | 1 | 1 | 0 |
| `test_auto_regulation.py` | 10 | 15 | 5 |
| `test_auto_start_stop.py` | 6 | 7 | 1 |
| `test_auto_tpi.py` | 51 | 68 | 1 |
| `test_auto_tpi_continuous.py` | 7 | 7 | 0 |
| `test_auto_tpi_realistic.py` | 2 | 8 | 0 |
| `test_auto_tpi_simulation.py` | 1 | 1 | 1 |
| `test_binary_sensors.py` | 6 | 6 | 1 |
| `test_bugs.py` | 17 | 35 | 7 |
| `test_calibration_modifier.py` | 6 | 6 | 0 |
| `test_central_boiler.py` | 28 | 34 | 7 |
| `test_central_boiler_startup.py` | 31 | 42 | 0 |
| `test_central_config.py` | 5 | 5 | 2 |
| `test_central_mode.py` | 9 | 9 | 6 |
| `test_central_power_manager.py` | 10 | 35 | 1 |
| `test_check_initial_state.py` | 17 | 43 | 1 |
| `test_climate_deprecations.py` | 13 | 36 | 0 |
| `test_config_flow.py` | 10 | 13 | 5 |
| `test_cycle_scheduler.py` | 55 | 78 | 0 |
| `test_cycle_tick_logic.py` | 18 | 26 | 0 |
| `test_ema.py` | 1 | 1 | 0 |
| `test_entity_id_change.py` | 3 | 3 | 0 |
| `test_external_feature_manager.py` | 11 | 11 | 0 |
| `test_external_runtime_contracts.py` | 29 | 36 | 0 |
| `test_feedback.py` | 5 | 5 | 0 |
| `test_follow_device_changes_plugin.py` | 4 | 5 | 0 |
| `test_humidity.py` | 15 | 18 | 0 |
| `test_inhibition.py` | 54 | 63 | 0 |
| `test_inverted_switch.py` | 1 | 1 | 1 |
| `test_issue_2194.py` | 4 | 7 | 0 |
| `test_issue_2269.py` | 4 | 4 | 0 |
| `test_issue_2346.py` | 6 | 33 | 0 |
| `test_keep_regulating_when_stopped.py` | 7 | 10 | 0 |
| `test_last_seen.py` | 1 | 1 | 1 |
| `test_llm_central_configuration.py` | 13 | 20 | 0 |
| `test_llm_diagnostics.py` | 30 | 60 | 0 |
| `test_llm_mode.py` | 5 | 24 | 0 |
| `test_llm_tpi.py` | 22 | 49 | 0 |
| `test_lock.py` | 6 | 11 | 0 |
| `test_manual_override.py` | 29 | 29 | 0 |
| `test_migration.py` | 11 | 22 | 0 |
| `test_motion.py` | 7 | 12 | 5 |
| `test_multiple_switch.py` | 4 | 4 | 4 |
| `test_open_window_algo.py` | 3 | 3 | 1 |
| `test_overclimate.py` | 24 | 70 | 4 |
| `test_overclimate_sync_device_temp.py` | 5 | 5 | 2 |
| `test_overclimate_valve.py` | 22 | 70 | 7 |
| `test_pi.py` | 12 | 12 | 0 |
| `test_power.py` | 27 | 55 | 10 |
| `test_presence.py` | 1 | 7 | 1 |
| `test_recalibrate_valves.py` | 2 | 2 | 0 |
| `test_recorder_export.py` | 8 | 17 | 0 |
| `test_reload_race_condition.py` | 2 | 2 | 0 |
| `test_repair_incorrect_state_manager.py` | 7 | 59 | 0 |
| `test_runtime_api_refresh.py` | 5 | 5 | 0 |
| `test_safety.py` | 7 | 12 | 3 |
| `test_sensors.py` | 6 | 6 | 2 |
| `test_service_configuration.py` | 6 | 12 | 0 |
| `test_set_temperature_hvac_mode.py` | 9 | 9 | 0 |
| `test_setpoint_modifier.py` | 16 | 21 | 0 |
| `test_start.py` | 8 | 8 | 0 |
| `test_state_manager.py` | 16 | 69 | 0 |
| `test_swing_mode.py` | 2 | 2 | 0 |
| `test_switch_ac.py` | 1 | 1 | 1 |
| `test_switch_keep_alive.py` | 10 | 25 | 0 |
| `test_temp_number.py` | 10 | 11 | 5 |
| `test_timed_preset.py` | 32 | 41 | 0 |
| `test_tpi.py` | 8 | 21 | 2 |
| `test_tpi_class_isolation.py` | 2 | 2 | 0 |
| `test_tpi_history.py` | 8 | 16 | 0 |
| `test_tpi_identification.py` | 8 | 9 | 0 |
| `test_tpi_identification_safety.py` | 15 | 48 | 0 |
| `test_tpi_regulation.py` | 7 | 23 | 0 |
| `test_tpi_valve_history.py` | 10 | 26 | 0 |
| `test_under_state_manager.py` | 5 | 7 | 0 |
| `test_underlying_hooks.py` | 22 | 22 | 0 |
| `test_underlying_unavailable.py` | 3 | 3 | 0 |
| `test_unrecorded_attributes.py` | 3 | 3 | 0 |
| `test_valve.py` | 6 | 8 | 3 |
| `test_valve_write_hook.py` | 10 | 10 | 0 |
| `test_virtual_switch.py` | 1 | 10 | 0 |
| `test_window.py` | 23 | 23 | 21 |
| `test_window_feature_manager.py` | 13 | 44 | 2 |
| **Total** | **960** | **1,703** | **113** |

## Complete definition-by-definition classification

Every collected definition appears exactly once below. The labels apply to
all its parameter cases unless a task above explicitly targets one row.
Consult the actionable tasks above before changing DELETE, REWRITE or ADAPT
entries. KEEP means preserve the current scenario in the initial pass, not
a proof that it is optimal or a guarantee of future coverage.

| Classification | Definitions | Collected cases |
|---|---:|---:|
| Delete | 3 | 3 |
| Rewrite | 18 | 36 |
| Adapt | 63 | 157 |
| Keep | 876 | 1507 |
| **Total** | **960** | **1,703** |

A rewrite can combine cases or split a scenario; these totals are not a
forecast of the final suite size. Scientific and other skipped cases are
included in the collection counts.

### [test_auto_fan_plugin_integration.py](../tests/test_auto_fan_plugin_integration.py)
- [ ] **KEEP (1):** `test_external_auto_fan_controls_underlying`

### [test_auto_regulation.py](../tests/test_auto_regulation.py)
- [x] **ADAPT (1):** `test_over_climate_regulation_limitations`
- [ ] **KEEP (9):** `test_over_climate_regulation`, `test_over_climate_regulation_ac_mode`, `test_over_climate_ac_preset_temperatures_publish_cool_target`, `test_over_climate_regulation_use_device_temp`, `test_over_climate_regulation_dtemp_null`, `test_over_climate_regulation_calculation_scheduled`, `test_over_climate_set_regulation_mode_none_replaces_algo`, `test_over_climate_device_steps`, `test_over_climate_no_regulation_outside_heat_cool`

### [test_auto_start_stop.py](../tests/test_auto_start_stop.py)
- [ ] **KEEP (6):** `test_auto_start_stop_off_preset_change_updates_climate_state`, `test_auto_start_stop_fast_heat_window`, `test_auto_start_stop_fast_heat_window_mixed`, `test_auto_start_stop_dry_stop_mode_uses_ac_preset_temp`, `test_auto_start_stop_cool_activity_window_keeps_auto_stop`, `test_auto_start_stop_stop_mode_transitions`

### [test_auto_tpi.py](../tests/test_auto_tpi.py)
- [x] **REWRITE (1):** `test_auto_tpi_realized_power_integration`
- [x] **ADAPT (2):** `test_should_learn_disabled`, `test_should_learn_power_saturation`
- [ ] **KEEP (48):** `test_auto_tpi_mode_fires_local_event_name`, `test_initialization`, `test_load_data_no_existing`, `test_load_data_existing`, `test_save_data`, `test_update_state`, `test_should_learn_basic`, `test_disabled_learning_does_not_report_cycle_failures`, `test_kint_window_slow_rise_increases_kint`, `test_each_kint_window_weighs_less_than_the_previous_one`, `test_kint_window_fast_rise_decreases_kint`, `test_kint_window_not_opened_near_setpoint`, `test_kint_window_reset_by_invalid_cycle`, `test_kext_waits_for_settling_after_setpoint_change`, `test_kext_settling_requires_room_near_setpoint`, `test_cycle_lifecycle`, `test_cycle_judges_central_boiler_over_on_phase`, `test_cycle_without_on_phase_ignores_central_boiler`, `test_should_learn_central_boiler_off`, `test_should_learn_heating_failure`, `test_initialization_reset_bug`, `test_update_realized_power`, `test_update_realized_power_no_cycle`, `test_control_heating_recalculates_demand_after_auto_tpi_coef_sync`, `test_central_boiler_ran_for_auto_tpi`, `test_added_to_hass_applies_learned_coefs_to_algorithm`, `test_climate_publishes_auto_tpi_diagnostics_entity`, `test_written_coefficients_are_reported_to_the_regulation`, `test_starting_kext_counts_for_two_samples`, `test_load_aligns_stored_coefficients_with_configuration_outside_sessions`, `test_continuous_kext_is_applied_to_the_regulation`, `test_small_continuous_kext_steps_reach_the_regulation`, `test_previous_learning_raises_a_relearn_issue`, `test_kint_window_opens_right_after_saturation`, `test_kint_window_delays_tolerate_cycle_end_drift`, `test_kint_window_duration_follows_the_previous_rise`, `test_one_late_cycle_does_not_stop_learning`, `test_session_after_previous_method_starts_from_default_kint`, `test_kint_trend_counts_steps_in_the_same_direction`, `test_learning_does_not_end_while_kint_keeps_moving`, `test_setpoint_reached_without_kint_window_brings_kint_down`, `test_setpoint_approach_with_a_kint_window_leaves_kint_to_the_windows`, `test_invalid_cycle_drops_the_setpoint_approach`, `test_setpoint_change_drops_the_setpoint_approach`, `test_kint_too_high_issue_of_earlier_versions_is_removed`, `test_auto_tpi_receives_plugin_heating_failure`, `test_tpi_parameters_service_updates_the_auto_tpi_reference`, `test_auto_tpi_start_leaves_central_tpi_config_without_reload`

### [test_auto_tpi_continuous.py](../tests/test_auto_tpi_continuous.py)
- [x] **ADAPT (2):** `test_should_learn_continuous_disabled`, `test_perform_learning_continuous_kext_skips_indoor`
- [ ] **KEEP (5):** `test_should_learn_continuous_basics`, `test_perform_learning_continuous_kext_allows_outdoor`, `test_filtered_state_hides_indoor_counters`, `test_on_cycle_completed_triggers_perform_learning`, `test_continuous_kext_can_persist_without_main_learning`

### [test_auto_tpi_realistic.py](../tests/test_auto_tpi_realistic.py)
- [x] **REWRITE (2):** `test_auto_tpi_kint_does_not_collapse`, `test_auto_tpi_kext_converges`

### [test_auto_tpi_simulation.py](../tests/test_auto_tpi_simulation.py)
- [x] **ADAPT (1):** `test_auto_tpi_convergence_simulation`

### [test_binary_sensors.py](../tests/test_binary_sensors.py)
- [ ] **KEEP (6):** `test_safety_binary_sensors`, `test_overpowering_binary_sensors`, `test_window_binary_sensors`, `test_motion_binary_sensors`, `test_presence_binary_sensors`, `test_binary_sensors_over_climate_minimal`

### [test_bugs.py](../tests/test_bugs.py)
- [x] **REWRITE (1):** `test_bug_64`
- [ ] **KEEP (16):** `test_bug_63`, `test_bug_272`, `test_bug_407`, `test_bug_500_1`, `test_bug_500_2`, `test_bug_500_3`, `test_bug_465`, `test_bug_1379`, `test_bug_1777`, `test_bug_1921_keep_active_cycle_when_next_repeat_becomes_zero`, `test_bug_activity_preset_temperature_change`, `test_bug_1884`, `test_bug_1947`, `test_bug_2003`, `test_bug_2260`, `test_fahrenheit_precision_matches_step`

### [test_calibration_modifier.py](../tests/test_calibration_modifier.py)
- [x] **ADAPT (2):** `test_clamp_and_round`, `test_no_write_when_equal_to_the_current_offset`
- [ ] **KEEP (4):** `test_request_content`, `test_called_only_in_calibration_mode`, `test_inverted_sign`, `test_exception_is_isolated`

### [test_central_boiler.py](../tests/test_central_boiler.py)
- [x] **ADAPT (1):** `test_update_central_boiler_state_multiple`
- [ ] **KEEP (27):** `test_total_power_active_boiler_sensor_converts_to_central_unit`, `test_central_boiler_power_threshold_uses_the_sensor_unit`, `test_boiler_power_threshold_restores_legacy_watts_in_kilowatts`, `test_central_boiler_logs_missing_entities`, `test_add_a_central_config_with_boiler`, `test_update_central_boiler_state_simple`, `test_update_central_boiler_state_simple_valve`, `test_central_boiler_over_valve_floor_and_initial_state_catchup`, `test_update_central_boiler_state_simple_climate`, `test_update_central_boiler_state_simple_climate_power`, `test_update_central_boiler_state_simple_climate_valve_regulation`, `test_bug_339`, `test_central_boiler_restarts_activation_delay_after_demand_drops`, `test_central_boiler_remembers_when_it_was_on`, `test_central_boiler_cancel_delayed_activation`, `test_central_boiler_excludes_offline_climate`, `test_central_boiler_keep_alive_disabled`, `test_central_boiler_keep_alive_enabled`, `test_central_boiler_keep_alive_resends_command`, `test_central_boiler_keep_alive_respects_delayed_activation`, `test_central_boiler_template_value_rendered_on_activation`, `test_central_boiler_template_value_rendered_on_deactivation`, `test_central_boiler_template_rerendered_on_keep_alive`, `test_central_boiler_template_render_error_raises`, `test_central_boiler_template_render_error_on_activation_keeps_state`, `test_central_boiler_template_render_error_on_deactivation_keeps_state`, `test_central_boiler_block_template_rendered`

### [test_central_boiler_startup.py](../tests/test_central_boiler_startup.py)
- [ ] **KEEP (31):** `test_counter_updated_when_underlying_becomes_active_during_initialisation`, `test_counter_updates_on_vtherm_state_change_when_ready`, `test_delayed_activation_after_underlying_initialisation`, `test_no_recalculation_when_vtherm_not_ready`, `test_initial_counter_refresh_with_missing_component`, `test_initialisation_of_nonparticipant_does_not_refresh_counter`, `test_counter_excludes_only_offline_devices`, `test_counter_refreshed_after_single_entry_reload`, `test_counter_listener_rearmed_for_current_participants`, `test_counter_listener_released_on_removal`, `test_valve_regulation_repeated_completions_are_idempotent`, `test_boiler_entity_missing_defers_deactivate_until_it_appears`, `test_boiler_entity_present_but_demand_not_populated_sends_nothing`, `test_zero_before_vtherms_have_started_sends_nothing`, `test_reload_with_boiler_needed_sends_no_off`, `test_reload_with_changed_services_resends_the_state`, `test_demand_above_threshold_after_restart_activates_after_delay`, `test_boiler_entity_unavailable_when_delayed_activation_fires_is_retried`, `test_activation_on_unavailable_boiler_entity_without_delay_is_retried`, `test_demand_change_during_outage_restarts_the_activation_delay`, `test_boiler_entity_listener_is_neither_duplicated_nor_leaked`, `test_unloading_the_central_config_removes_the_boiler_entity_listener`, `test_unset_service_is_not_blocked`, `test_normal_transitions_and_keep_alive_are_unchanged`, `test_demand_drop_still_cancels_a_pending_activation`, `test_event_log_shows_the_total_power_values`, `test_real_reload_with_boiler_needed_sends_no_off`, `test_boiler_state_is_decided_when_vtherms_have_started`, `test_init_vtherm_links_notifies_vtherms_started`, `test_ha_startup_waits_for_vtherm_links_to_be_initialized`, `test_setup_when_ha_is_running_does_not_keep_waiting`

### [test_central_config.py](../tests/test_central_config.py)
- [ ] **KEEP (5):** `test_add_a_central_config`, `test_minimal_over_switch_wo_central_config`, `test_full_over_switch_wo_central_config`, `test_full_over_switch_with_central_config`, `test_over_switch_with_central_config_but_no_central_config`

### [test_central_mode.py](../tests/test_central_mode.py)
- [x] **ADAPT (1):** `test_config_with_central_mode_none`
- [ ] **KEEP (8):** `test_config_with_central_mode_true`, `test_config_with_central_mode_false`, `test_switch_change_central_mode_true`, `test_switch_ac_change_central_mode_true`, `test_climate_ac_change_central_mode_false`, `test_climate_ac_only_change_central_mode_true`, `test_switch_change_central_mode_true_with_window`, `test_switch_change_central_mode_true_with_cool_only_and_window`

### [test_central_power_manager.py](../tests/test_central_power_manager.py)
- [x] **REWRITE (2):** `test_central_power_manager_power_event`, `test_central_power_manager_max_power_event`
- [ ] **KEEP (8):** `test_power_unit_conversion_accepts_selector_keys_and_ha_units`, `test_central_power_unit_auto_recognizes_ha_sensor_unit`, `test_central_power_unit_auto_falls_back_to_watt`, `test_central_power_unit_auto_recognizes_max_power_sensor_unit`, `test_central_power_manager_init`, `test_central_power_manageer_find_vtherms`, `test_central_power_manageer_calculate_shedding`, `test_central_power_manager_start_vtherm_power`

### [test_check_initial_state.py](../tests/test_check_initial_state.py)
- [x] **ADAPT (4):** `test_check_initial_state_underlying_switch`, `test_check_initial_state_underlying_valve`, `test_check_initial_state_underlying_climate`, `test_check_initial_state_underlying_climate_valve`
- [ ] **KEEP (13):** `test_valve_regulation_bootstraps_unknown_degrees_without_feedback`, `test_valve_regulation_bootstrap_rejection_remains_uninitialized`, `test_valve_regulation_bootstrap_invalid_bounds_do_not_write`, `test_valve_regulation_unavailable_target_blocks_the_entire_pair`, `test_valve_regulation_numeric_degrees_keep_normal_initialization_flow`, `test_switch_check_and_repair_waits_for_first_observation`, `test_switch_inhibition_resync_preserves_unknown_state`, `test_underlying_valve_activity_uses_raw_demand_and_physical_floor`, `test_underlying_valve_is_active_at_opening_threshold`, `test_underlying_valve_turn_off_resets_raw_demand`, `test_underlying_valve_activity_falls_back_to_entity_minimum`, `test_check_initial_state_underlying_valve_closes_to_effective_floor`, `test_check_initial_state_underlying_valve_catches_up_with_restored_demand`

### [test_climate_deprecations.py](../tests/test_climate_deprecations.py)
- [ ] **KEEP (13):** `test_no_vtherm_class_provides_a_deprecated_name_without_its_replacement`, `test_native_temperature_members_are_vtherm_properties`, `test_vtherm_contract_names_are_served_by_vtherm`, `test_read_device_model_returns_the_model_of_a_device_info`, `test_read_device_model_returns_the_model_of_a_mapping`, `test_read_device_model_returns_none_without_a_model`, `test_central_power_manager_selects_vtherms_whatever_the_other_device_infos`, `test_init_vtherm_links_starts_the_vtherms_whatever_the_other_device_infos`, `test_init_vtherm_preset_with_central_initializes_the_vtherms_whatever_the_other_device_infos`, `test_notify_central_mode_change_reaches_the_vtherms_whatever_the_other_device_infos`, `test_fahrenheit_over_switch_temperatures_have_no_double_conversion`, `test_fahrenheit_over_climate_temperatures_have_no_double_conversion`, `test_no_ha_deprecation_warnings_emitted_at_runtime`

### [test_config_flow.py](../tests/test_config_flow.py)
- [x] **REWRITE (2):** `test_user_config_flow_over_switch`, `test_user_config_flow_over_climate_valve`
- [x] **ADAPT (1):** `test_config_flow_main_power_unit_options_and_acceptance`
- [ ] **KEEP (7):** `test_show_form`, `test_config_flow_central_power_unit_options_and_acceptance`, `test_user_config_flow_over_climate`, `test_user_config_flow_over_switch_bug_552_tpi`, `test_user_config_flow_valve_min_max_opening_degrees_error`, `test_central_config_hidden_when_exists`, `test_config_flow_central_boiler_template_validation`

### [test_cycle_scheduler.py](../tests/test_cycle_scheduler.py)
- [ ] **KEEP (55):** `TestCycleSchedulerLifecycle::test_refused_start_stops_before_next_underlying`, `TestCycleSchedulerLifecycle::test_command_error_keeps_existing_handling`, `TestCycleSchedulerLifecycle::test_cleanup_error_does_not_continue_start`, `TestCycleSchedulerLifecycle::test_none_result_is_not_refusal`, `TestCycleSchedulerLifecycle::test_refusal_does_not_clean_replaced_or_cancelling_cycle`, `TestCycleSchedulerLifecycle::test_later_tick_refusal_cancels_both_handles_and_stops_all`, `TestCycleSchedulerLifecycle::test_interruption_cancels_undistributed_deadlines`, `TestCycleSchedulerLifecycle::test_start_cycle_single_underlying`, `TestCycleSchedulerLifecycle::test_start_cycle_two_underlyings`, `TestCycleSchedulerLifecycle::test_hvac_off_turns_off_all`, `TestCycleSchedulerLifecycle::test_zero_on_time_turns_off_all`, `TestCycleSchedulerLifecycle::test_zero_on_time_turns_off_unobserved_on_command`, `TestCycleSchedulerLifecycle::test_full_power_all_on_immediately`, `TestCycleSchedulerLifecycle::test_cancel_cycle`, `TestCycleSchedulerLifecycle::test_no_restart_without_force`, `TestCycleSchedulerLifecycle::test_force_restart_cancels_previous`, `TestCycleSchedulerCallbacks::test_cycle_start_callback_fired`, `TestCycleSchedulerCallbacks::test_cycle_end_callback_fired`, `TestCycleSchedulerCallbacks::test_cycle_end_callback_fired_in_valve_mode`, `TestCycleSchedulerCallbacks::test_apply_valve_update_keeps_current_cycle_callbacks_stable`, `TestCycleSchedulerCallbacks::test_valve_cycle_uses_command_retained_by_thermostat`, `TestCycleSchedulerCallbacks::test_valve_mid_cycle_update_contributes_to_realized_power`, `TestCycleSchedulerCallbacks::test_callback_error_does_not_break_cycle`, `TestMasterCycleEnd::test_cycle_end_does_not_turn_off_underlyings`, `TestMasterCycleEnd::test_cycle_end_full_power_no_turn_off`, `TestMasterCycleEnd::test_cycle_end_increments_energy`, `TestMasterCycleEnd::test_cycle_end_restarts_cycle`, `TestUnderlyingStateUpdates::test_underlying_times_updated`, `TestCommandReceipts::test_scheduler_implements_receipt_protocol`, `TestCommandReceipts::test_switch_cycle_start_receipt`, `TestCommandReceipts::test_switch_repeat_keeps_request_id`, `TestCommandReceipts::test_switch_pending_request_receipt_at_next_cycle`, `TestCommandReceipts::test_switch_min_on_off_alteration_is_sticky`, `TestCommandReceipts::test_untagged_request_receipt`, `TestCommandReceipts::test_idle_cycle_kept_with_other_request_id`, `TestCommandReceipts::test_no_receipt_callback_keeps_behaviour`, `TestCommandReceipts::test_receipt_callback_exception_is_isolated`, `TestCommandReceipts::test_unregister_receipt_callback`, `TestCommandReceipts::test_valve_cycle_start_and_running_updates`, `TestCommandReceipts::test_valve_retained_by_dpercent_is_sticky`, `TestCommandReceipts::test_valve_deferred_update_receipt`, `TestCommandReceipts::test_no_receipt_while_inhibited`, `test_reachable_minimum_duration_grid`, `TestMinimumDurationEquality::test_late_tick_at_minimum`, `TestMinimumDurationEquality::test_published_on_time_not_below_min`, `TestMinimumDurationEquality::test_published_off_time_not_below_min`, `TestMinimumDurationEquality::test_switch_on_at_equality`, `TestMinimumDurationEquality::test_switch_off_at_equality`, `TestMinimumDurationEquality::test_elapsed_duration_guard_is_strict`, `TestMinimumDurationEquality::test_postponed_on_at_equality_keeps_duration`, `TestMinimumDurationEquality::test_insufficient_1728_seconds_is_rejected`, `TestMinimumDurationEquality::test_float_residual_cycle_executes`, `TestMinimumDurationEquality::test_zero_minima_execute_on_and_off`, `TestMinimumDurationEquality::test_switch_off_every_cycle_at_equality`, `TestMinimumDurationEquality::test_default_minima_cycle_behaviour`

### [test_cycle_tick_logic.py](../tests/test_cycle_tick_logic.py)
- [ ] **KEEP (18):** `test_late_tick_at_minimum`, `test_elapsed_duration_guard_is_strict`, `test_compute_circular_offsets`, `test_compute_target_state_normal`, `test_compute_target_state_wrap_around`, `test_evaluate_need_on_nominal`, `test_evaluate_need_on_racollage_min_activation`, `test_evaluate_need_on_racollage_min_deactivation`, `test_evaluate_need_on_equality_is_applied`, `test_evaluate_need_on_racollage_negative`, `test_evaluate_need_off_nominal`, `test_evaluate_need_off_racollage_min_activation`, `test_evaluate_need_off_equality_is_applied`, `test_evaluate_need_off_racollage_negative`, `test_compute_e_eff`, `test_is_duration_sufficient_bounds`, `test_evaluate_need_on_float_residual_equality`, `test_evaluate_need_off_float_residual_equality`

### [test_ema.py](../tests/test_ema.py)
- [x] **ADAPT (1):** `test_ema_basics`

### [test_entity_id_change.py](../tests/test_entity_id_change.py)
- [ ] **KEEP (3):** `test_every_entity_class_is_renamed_in_place`, `test_renamed_thermostat_keeps_its_underlying_and_companion_listeners`, `test_central_boiler_follows_renamed_entities`

### [test_external_feature_manager.py](../tests/test_external_feature_manager.py)
- [ ] **KEEP (11):** `test_late_factory_starts_manager_once`, `test_auto_start_stop_manager_prefers_external_stable_name`, `test_heating_failure_detection_uses_external_manager`, `test_heating_failure_detection_absent_without_plugin`, `test_auto_start_stop_manager_is_none_without_external_plugin`, `test_removing_external_manager_and_reloading_clears_auto_start_stop_manager`, `test_external_feature_manager_refreshed_each_cycle`, `test_reload_only_entry_keeps_feature_manager`, `test_reload_only_entry_keeps_prop_algorithm`, `test_unload_last_entry_without_plugin_removes_api`, `test_removal_while_the_late_handler_loads_stops_the_startup`

### [test_external_runtime_contracts.py](../tests/test_external_runtime_contracts.py)
- [x] **REWRITE (1):** `test_no_observation_before_initialization_nor_unconfigured`
- [x] **ADAPT (4):** `test_underlying_diagnostics_copy_the_facts`, `test_observations_carry_delivered_values`, `test_internal_fan_request_is_not_a_user_gesture`, `test_invalid_delivered_value_is_still_observed`
- [ ] **KEEP (24):** `test_variation_runtime_tracks_requested_state`, `test_runtime_hold_is_released_only_by_real_intention_changes`, `test_underlying_diagnostics_empty_without_climate`, `test_observations_for_unavailable_and_removed`, `test_external_commands_notify_accepted_user_commands`, `test_external_commands_are_notified_before_application`, `test_rejected_commands_are_not_notified`, `test_timed_preset_expiration_is_an_internal_command`, `test_recalibration_is_one_internal_command`, `test_external_demand_manual_semantics_and_stale`, `test_external_demand_rejects_invalid_temperature`, `test_external_demand_reports_commands_and_deferred_resend`, `test_plugin_demand_uses_automation_lock_independent_of_context`, `test_failure_after_state_calculation_restores_effective_state`, `test_failed_demand_does_not_restore_over_a_newer_intention`, `test_already_present_setpoint_updates_reference`, `test_external_demand_admission_and_off`, `test_external_demand_preserves_manual_override_resume`, `test_external_demand_failure_restores_requested_and_timed_state`, `test_external_demand_rechecks_revision_after_hook`, `test_external_demand_refused_during_recalibration`, `test_induced_service_failure_is_reported`, `test_removal_observation_survives_normal_handler_failure`, `test_expiration_notification_cannot_extend_a_bounded_hold`

### [test_feedback.py](../tests/test_feedback.py)
- [ ] **KEEP (5):** `test_feedback_safety`, `test_feedback_clamping`, `test_feedback_no_algo_method`, `test_feedback_timing`, `test_tpi_off_cancels_running_cycle_even_if_underlying_is_already_off`

### [test_follow_device_changes_plugin.py](../tests/test_follow_device_changes_plugin.py)
- [x] **ADAPT (4):** `test_adopt_unloaded_legacy_switch`, `test_dedicated_entry_can_host_switch_without_global`, `test_switches_follow_plugin_configuration`, `test_off_is_followed_after_plugin_loads_late`

### [test_humidity.py](../tests/test_humidity.py)
- [x] **REWRITE (1):** `test_explicit_humidity_updates_and_invalid_states`
- [x] **ADAPT (1):** `test_humidity_manager_retries_at_most_three_times_and_cleans_up`
- [ ] **KEEP (13):** `test_humidity_manager_auto_detects_first_candidate`, `test_humidity_manager_explicit_sensor_skips_auto_detection`, `test_humidity_manager_disabled_skips_detection_and_sensor`, `test_humidity_manager_without_source_does_not_warn`, `test_humidity_manager_warns_once_when_explicit_sensor_is_unavailable`, `test_humidity_manager_callback_publishes_valid_and_invalid_values`, `test_humidity_manager_retry_detects_sensor_when_registry_is_ready`, `test_humidity_manager_does_not_duplicate_listener`, `test_humidity_manager_is_registered_by_base_thermostat`, `test_base_thermostat_current_humidity_delegates_to_manager`, `test_thermostat_climate_uses_underlying_only_without_manager_source`, `test_auto_detection_returns_no_candidate_without_temperature_registry_entry`, `test_auto_detection_returns_first_registry_humidity_candidate`

### [test_inhibition.py](../tests/test_inhibition.py)
- [x] **DELETE (1):** `test_second_startup_without_api_call_does_not_restore_again`
- [x] **ADAPT (2):** `test_entry_stop_is_sent_even_if_reported_off`, `test_valve_entry_stop_is_sent_even_if_reported_closed`
- [ ] **KEEP (51):** `test_no_inhibition_keeps_historic_behavior`, `test_api_facade_contract`, `test_switch_set_true_single_stop_and_hold`, `test_switch_set_false_sends_nothing`, `test_switch_intent_retained_and_exit_heat`, `test_switch_exit_off_turns_off_manual_device`, `test_switch_repair_does_not_turn_on_when_thermostat_is_off`, `test_switch_repair_can_turn_on_when_thermostat_is_heating`, `test_switch_exit_heat_with_device_turned_on_by_hand`, `test_switch_command_during_exit_reconciliation_is_blocked`, `test_switch_exit_failure_returns_to_inhibition`, `test_switch_unavailable_device_does_not_fail_exit`, `test_switch_window_eco_exit`, `test_restart_after_entry_stop`, `test_restart_during_exit_reconciliation_is_restored_closed`, `test_restart_during_exit_without_requested_stop_sends_nothing`, `test_second_startup_does_not_restore_again`, `test_restart_with_pending_entry_stop`, `test_restart_without_snapshot_is_historic`, `test_set_and_unset_before_ready_are_deferred`, `test_climate_set_true_hold_and_exit`, `test_climate_set_false_and_exit_off`, `test_climate_delayed_resend_timer_is_blocked`, `test_valve_set_true_hold_and_exit`, `test_valve_exit_heat_reopens`, `test_valve_exit_closes_valve_opened_by_hand`, `test_climate_valve_set_true_hold_seed_and_exit`, `test_climate_valve_restart_inhibited_unknown_degree_seeded_at_unset`, `test_climate_valve_exit_off_closes_valve_opened_by_hand`, `test_climate_valve_set_false_sends_nothing`, `test_state_manager_inhibition_priority`, `test_state_manager_window_eco_applies_requested_mode`, `test_state_manager_window_eco_frost_keeps_lower_constraints`, `test_set_before_ready_defers_the_entry_stop`, `test_climate_swing_and_humidity_dropped_with_warning`, `test_cancelled_exit_rolls_back_to_inhibition`, `test_joiner_of_a_cancelled_exit_runs_its_own_exit`, `test_cancelled_set_is_completed`, `test_last_call_wins_when_set_is_queued_during_exit`, `test_call_before_restore_is_refused`, `test_call_before_restore_on_non_inhibited_snapshot`, `test_restore_happens_before_the_managers_start`, `test_valve_change_during_exit_is_reconciled`, `test_climate_valve_change_during_exit_is_reconciled`, `test_switch_keep_alive_rearmed_after_exit_with_dropped_command`, `test_dropped_turn_off_during_exit_keeps_the_power_reservation`, `test_set_and_unset_return_after_the_dump`, `test_blocked_turn_off_releases_the_power_reservation`, `test_dumps_are_coalesced`, `test_no_inhibition_same_commands_as_without_the_core`, `test_gate_closed_before_the_managers_start`

### [test_inverted_switch.py](../tests/test_inverted_switch.py)
- [x] **REWRITE (1):** `test_inverted_switch`

### [test_issue_2194.py](../tests/test_issue_2194.py)
- [x] **ADAPT (1):** `test_off_commanded_by_vtherm_honours_min_deactivation`
- [ ] **KEEP (3):** `test_restart_keeps_the_whole_on_phase`, `test_reload_after_a_real_stop_honours_min_deactivation`, `test_keep_on_duration_when_postponed`

### [test_issue_2269.py](../tests/test_issue_2269.py)
- [x] **REWRITE (1):** `test_quick_off_on_before_the_relay_confirms_turns_the_relay_back_on`
- [ ] **KEEP (3):** `test_off_before_the_relay_confirms_a_turn_on_turns_the_relay_off`, `test_first_tick_turns_on_a_relay_commanded_off_but_still_shown_on`, `test_first_tick_turns_off_a_relay_commanded_on_but_still_shown_off`

### [test_issue_2346.py](../tests/test_issue_2346.py)
- [ ] **KEEP (6):** `test_schema_refuses_non_positive_step`, `test_schema_accepts_valid_step`, `test_schema_defaults_the_step`, `test_sanitize_temperature_step`, `test_config_flow_refuses_non_positive_step`, `test_stored_non_positive_step_falls_back_to_default`

### [test_keep_regulating_when_stopped.py](../tests/test_keep_regulating_when_stopped.py)
- [ ] **KEEP (7):** `test_keep_regulating_when_stopped`, `test_restart_sends_at_once_without_a_forced_cycle`, `test_first_send_after_regulating_stopped_is_forced`, `test_setpoint_modifiers_not_called_while_stopped`, `test_regulation_frozen_when_stopped_without_the_flag`, `test_keeps_regulating_only_for_an_auto_start_stop_off`, `test_without_external_manager_never_keeps_regulating`

### [test_last_seen.py](../tests/test_last_seen.py)
- [ ] **KEEP (1):** `test_last_seen_feature`

### [test_llm_central_configuration.py](../tests/test_llm_central_configuration.py)
- [ ] **KEEP (13):** `test_central_present_and_inherited_values`, `test_no_central_configuration`, `test_mode_participation_does_not_imply_inheritance`, `test_central_settings_require_authorized_loaded_target`, `test_nonadmin_sees_only_used_groups`, `test_disabled_central_is_present_but_not_used`, `test_presets_are_effective_values_not_stale_entry_data`, `test_power_units_keep_central_and_effective_values_separate`, `test_multiple_active_centrals_do_not_guess`, `test_list_does_not_disclose_unreadable_thermostat_inheritance`, `test_central_read_failure_preserves_state_diagnosis`, `test_central_fields_are_projected_not_config_dump`, `test_loaded_ha_thermostat_reports_actual_central_merge`

### [test_llm_diagnostics.py](../tests/test_llm_diagnostics.py)
- [ ] **KEEP (30):** `test_log_cap_and_order`, `test_invalid_date`, `test_exact_offset_and_default_start`, `test_collector_errors`, `test_target_revalidated_after_executor`, `test_cancellation_propagates`, `test_plugin_cancellation_propagates`, `test_seven_plugin_adapters`, `test_unresolved_algorithm_is_not_counted_as_another_plugin`, `test_global_not_applied_when_algorithm_not_selected`, `test_selected_global_hysteresis_completeness_and_logical_activity`, `test_hysteresis_shared_publication_is_not_attributed_to_unselected_entry`, `test_plugin_global_status_reflects_actual_gaps`, `test_published_tools`, `test_invalid_parameters_and_period`, `test_inaccessible_target`, `test_unavailable_state_does_not_invalidate_loaded_target`, `test_local_diagnostic_failure_preserves_plugin`, `test_failure_global_is_not_claimed_applied`, `test_unloaded_failure_global_is_not_claimed_applicable`, `test_failure_targeted_values_override_global`, `test_unresolved_smartpi_keeps_published_diagnostic`, `test_unresolved_complete_publication_remains_partial`, `test_unresolved_diagnostic_failure_marks_minimum_not_met`, `test_sensor_must_belong_to_configured_plugin`, `test_invalid_inhibition_source_is_reported`, `test_bad_entry_does_not_hide_other_entries`, `test_naive_source_date_preserved_without_invented_timezone`, `test_source_publication_times_are_utc_and_preserve_raw`, `test_real_collector_synthetic_one_hour`

### [test_llm_mode.py](../tests/test_llm_mode.py)
- [ ] **KEEP (5):** `test_llm_mode_yaml`, `test_llm_mode_invalid_yaml`, `test_llm_exposure`, `test_mcp_only_preserves_entity_exposure`, `test_disabled_survives_last_entry_reload`

### [test_llm_tpi.py](../tests/test_llm_tpi.py)
- [ ] **KEEP (22):** `test_direct_partial_or_both_and_service_context`, `test_invalid_values_never_call_service`, `test_permissions`, `test_large_change_requires_bound_confirmation`, `test_changed_request_cannot_reuse_confirmation`, `test_current_values_changed_since_confirmation`, `test_service_failure_unknown_application_and_locked_readback`, `test_idempotent_write`, `test_exposure_rechecked_at_call_time`, `test_read_tools_unsupported_type_explicit_and_no_service`, `test_recorder_query_bounded_to_fourteen_days`, `test_unsupported_before_non_tpi`, `test_confirmation_expired`, `test_check_does_not_fit_or_bootstrap`, `test_direct_write_rejects_auto_tpi_without_history`, `test_successful_analysis_only_returns_proposal`, `test_recorder_missing_explicit_refusal`, `test_experimental_warning_required_before_application`, `test_tpi_read_permission_before_history`, `test_failed_valve_fit_preserves_warning_and_returns_no_pair`, `test_check_analysis_share_effective_regulation_rule`, `test_percentage_change_warning_boundaries`

### [test_lock.py](../tests/test_lock.py)
- [ ] **KEEP (6):** `test_lock_feature_services`, `test_lock_code_feature_services_with_code`, `test_lock_feature_behavior`, `test_lock_state_persistence`, `test_auto_relock_with_delay`, `test_auto_relock_disabled_with_zero_delay`

### [test_manual_override.py](../tests/test_manual_override.py)
- [ ] **KEEP (29):** `test_manual_override_duration_default_zero`, `test_manual_override_duration_specific`, `test_manual_override_duration_from_central`, `test_start_manual_override_from_preset`, `test_start_manual_override_disabled_or_no_preset`, `test_manual_override_restart_timer`, `test_manual_override_expiry_restores_original`, `test_manual_override_over_timed_preset_resumes`, `test_manual_override_over_timed_preset_expired_resume`, `test_set_timed_preset_replaces_manual_override`, `test_cancel_timed_preset_during_manual_override`, `test_cancel_manual_override_without_revert`, `test_manual_override_attributes_and_events`, `test_restore_manual_override_remaining`, `test_restore_manual_override_expired_with_stale_resume`, `test_set_temperature_duration_zero_unchanged`, `test_set_temperature_starts_override_and_reverts`, `test_set_temperature_no_override_without_preset`, `test_select_preset_cancels_manual_override`, `test_set_temperature_locked_no_override`, `test_override_when_hvac_off`, `test_repeated_set_temperature_keeps_original`, `test_override_during_timed_preset_resumes`, `test_override_expires_during_window_open`, `test_select_preset_none_during_override_refreshes_attributes`, `test_select_invalid_preset_keeps_override`, `test_restore_manual_override_invalid_resume_end_time`, `test_cancel_manual_override_event_reports_selected_preset`, `test_restart_during_override_keeps_manual_target_and_reverts`

### [test_migration.py](../tests/test_migration.py)
- [ ] **KEEP (11):** `test_migration_freezes_power_unit_from_legacy_configuration`, `test_migration_removes_obsolete_auto_tpi_keys`, `test_migration_security_safety`, `test_migration_of_central_config`, `test_migration_offset_calibration_configured`, `test_migration_offset_calibration_not_configured`, `test_migration_2_6_removes_obsolete_auto_start_stop_keys_and_entities`, `test_migration_2_6_cleanup_ignores_other_entries_and_platforms`, `test_cleanup_without_created_entities_is_harmless`, `test_heating_failure_cleanup_for_old_and_current_entries`, `test_auto_fan_cleanup_for_old_and_current_entries`

### [test_motion.py](../tests/test_motion.py)
- [x] **ADAPT (2):** `test_motion_feature_manager_refresh`, `test_motion_feature_manager_event`
- [ ] **KEEP (5):** `test_motion_management_time_not_enough`, `test_motion_management_time_enough_and_presence`, `test_motion_management_time_enough_and_not_presence`, `test_motion_management_with_stop_during_condition`, `test_motion_management_with_stop_during_condition_last_state_on`

### [test_multiple_switch.py](../tests/test_multiple_switch.py)
- [x] **ADAPT (3):** `test_one_switch_cycle`, `test_multiple_switchs`, `test_multiple_climates`
- [ ] **KEEP (1):** `test_multiple_switch_power_management`

### [test_open_window_algo.py](../tests/test_open_window_algo.py)
- [x] **ADAPT (1):** `test_open_window_algo_wrong`
- [ ] **KEEP (2):** `test_open_window_algo`, `test_open_window_algo_fake_point`

### [test_overclimate.py](../tests/test_overclimate.py)
- [x] **ADAPT (1):** `test_bug_82`
- [ ] **KEEP (23):** `test_plugin_fan_command_waits_after_temperature_command`, `test_over_climate_not_initialized`, `test_over_climate_direct_repair_does_not_wait_for_previous_command`, `test_over_climate_repair_never_turns_on_when_thermostat_is_off`, `test_over_climate_valve_sleep_repair`, `test_over_climate_repair_returns_false_when_nothing_sent`, `test_auto_start_stop_preserves_underlying_tracking_cause`, `test_bug_615`, `test_bug_508`, `test_bug_524`, `test_ignore_temp_outside_minmax_range`, `test_manual_hvac_off_should_take_the_lead_over_window`, `test_multi_climate`, `test_underlying_climate_target_temperature_bounds_are_not_exposed`, `test_delayed_temperature_resend_uses_effective_setpoint`, `test_delayed_temperature_resend_cancelled_on_hvac_off`, `test_repair_resends_conforming_temperature_and_restarts_grace`, `test_matching_climate_mode_setpoint_difference_does_not_repair`, `test_climate_non_send_preserves_timestamp`, `test_repair_then_off_cancels_temperature_resend`, `test_fan_delay_and_timestamp_unchanged`, `test_under_climate_is_device_active`, `test_repeated_turn_off_preserves_last_mode`

### [test_overclimate_sync_device_temp.py](../tests/test_overclimate_sync_device_temp.py)
- [ ] **KEEP (5):** `test_over_climate_valve_multi_sync_calibration`, `test_over_climate_valve_multi_sync_temperature`, `test_sync_device_temperature_missing_entity_warns_only_when_ready`, `test_sync_device_temperature_refreshed_when_room_temperature_is_stable`, `test_sync_device_temperature_not_refreshed_without_sync_entities`

### [test_overclimate_valve.py](../tests/test_overclimate_valve.py)
- [x] **REWRITE (1):** `test_valve_sends_the_previous_setpoint_when_forced`
- [x] **ADAPT (1):** `test_over_climate_valve_period_keeps_deferred_recalculate`
- [ ] **KEEP (20):** `test_over_climate_valve_mono`, `test_over_climate_valve_multi_presence`, `test_over_climate_valve_multi_min_opening_degrees`, `test_over_climate_valve_vtherm_hvac_mode_sleep`, `test_over_climate_valve_sleep_uses_cool_in_ac_mode`, `test_over_climate_valve_period_min`, `test_min_max_closing_degrees_algo`, `test_valve_regulation_never_sends_below_effective_floor`, `test_over_climate_valve_max_opening_degree`, `test_over_climate_valve_bug_1798`, `test_valve_off_discards_previous_opening_target`, `test_valve_regulation_off_does_not_repeat_closed_commands`, `test_valve_off_before_initialization`, `test_valve_direct_repair_does_not_wait_for_last_command`, `test_valve_repair_opening_tolerance`, `test_valve_pair_service_timestamps_are_independent`, `test_valve_without_closing_and_hook_failure_preserves_send`, `test_over_climate_valve_target_adapted_to_device_step_is_not_resent`, `test_over_climate_valve_follows_cycle_command`, `test_over_climate_valve_command_receipts`

### [test_pi.py](../tests/test_pi.py)
- [x] **DELETE (1):** `test_pi_algorithm_light`
- [ ] **KEEP (11):** `test_pi_algorithm_basics`, `test_pi_algorithm_medium`, `test_pi_algorithm_strong`, `test_pi_algorithm_expert`, `test_pi_algorithm_time_delta`, `test_pi_algorithm_small_time_delta_sign_change`, `test_pi_algorithm_without_external_temp`, `test_pi_algorithm_without_external_temp_strong`, `test_pi_algorithm_without_room_temp`, `test_pi_algorithm_external_temp_warning_once`, `test_pi_algorithm_external_temp_warning_after_available_start`

### [test_power.py](../tests/test_power.py)
- [x] **ADAPT (1):** `test_power_feature_manager`
- [ ] **KEEP (26):** `test_power_manager_custom_attributes_use_configured_units`, `test_power_manager_checks_available_power_with_kilowatt_device`, `test_power_manager_falls_back_to_watt_for_an_invalid_persisted_unit`, `test_power_feature_manager_reserves_startup_power_per_underlying_for_multi_underlyings`, `test_multi_underlying_turn_on_maintains_known_heating_relays_with_zero_startup_power`, `test_multi_underlying_turn_on_checks_states_not_known_as_heating`, `test_multi_underlying_active_and_stopped_relays_are_counted_individually`, `test_multi_underlying_maintenance_preserves_reservation_for_next_relay_check`, `test_multi_underlying_known_heating_still_obeys_inhibition`, `test_multi_underlying_known_heating_propagates_service_failure`, `test_mono_underlying_turn_on_keeps_existing_power_check`, `test_issue_2206_strict_startup_budget`, `test_refusal_propagation_is_restricted_to_native_tpi`, `test_scheduler_abandons_real_command_gate_refusal`, `test_power_refusal_and_recovery_with_virtual_or_inverted_commands`, `test_power_feature_manager_set_overpowering`, `test_power_management_hvac_off`, `test_first_power_refusal_does_not_restart_cycle`, `test_issue_2206_settled_refusal_preserves_window_priority_and_changes`, `test_already_shedding_refusal_stops_real_multi_relay_cycle`, `test_power_management_hvac_on`, `test_issue_2206_two_idle_cycles_keep_raw_energy_amount`, `test_power_management_energy_over_switch`, `test_power_management_energy_over_climate`, `test_power_management_turn_off_while_shedding`, `test_power_management_over_climate_valve`

### [test_presence.py](../tests/test_presence.py)
- [x] **ADAPT (1):** `test_presence_feature_manager`

### [test_recalibrate_valves.py](../tests/test_recalibrate_valves.py)
- [x] **ADAPT (1):** `test_recalibrate_concurrent_guard`
- [ ] **KEEP (1):** `test_recalibrate_starts_task`

### [test_recorder_export.py](../tests/test_recorder_export.py)
- [ ] **KEEP (8):** `test_bad_dates`, `test_pages`, `test_permissions`, `test_native_recorder`, `test_missing_recorder`, `test_invalid_paging`, `test_shared_reader_preserves_raw_states_and_query_semantics`, `test_export_and_tpi_share_native_boundary_events`

### [test_reload_race_condition.py](../tests/test_reload_race_condition.py)
- [x] **REWRITE (1):** `test_cycle_scheduler_cancel_on_remove`
- [ ] **KEEP (1):** `test_underlying_switch_callbacks_cleared_after_remove`

### [test_repair_incorrect_state_manager.py](../tests/test_repair_incorrect_state_manager.py)
- [ ] **KEEP (7):** `test_switch_repair_requires_current_demand_for_on`, `test_repair_manager_command_grace`, `test_repair_manager_independent_commands_and_counters`, `test_real_underlying_repair_grace_and_direct_check`, `test_repair_preserves_missing_and_unavailable_state_behavior`, `test_repair_manager_readiness_disabled_and_pause`, `test_repair_manager_pause_and_retry_logs`

### [test_runtime_api_refresh.py](../tests/test_runtime_api_refresh.py)
- [ ] **KEEP (5):** `test_request_state_refresh_forces_a_recalculation`, `test_request_state_refresh_is_harmless_when_nothing_changed`, `test_request_state_refresh_is_a_noop_when_not_ready`, `test_has_valve_regulation_is_true_for_a_valve_regulated_thermostat`, `test_has_valve_regulation_is_false_without_valve_regulation`

### [test_safety.py](../tests/test_safety.py)
- [x] **ADAPT (3):** `test_safety_feature_manager_post_init`, `test_security_feature`, `test_security_feature_back_on_percent`
- [ ] **KEEP (4):** `test_safety_feature_manager_create`, `test_safety_manager_clears_proportional_override_when_requested_off`, `test_service_set_safety_with_delay_only`, `test_security_over_climate`

### [test_sensors.py](../tests/test_sensors.py)
- [x] **ADAPT (1):** `test_sensors_over_climate`
- [ ] **KEEP (5):** `test_thermostat_prop_passes_changed_flag_to_external_handler`, `test_thermostat_prop_passes_changed_true_to_external_handler`, `test_sensors_over_switch`, `test_external_proportional_sensors_over_switch`, `test_sensors_over_climate_minimal`

### [test_service_configuration.py](../tests/test_service_configuration.py)
- [ ] **KEEP (6):** `test_service_config_legacy_formats_unchanged`, `test_service_config_legacy_extra_parts_unchanged`, `test_service_config_template_value`, `test_service_config_template_with_slash_and_colon`, `test_service_config_block_template_value`, `test_service_config_errors`

### [test_set_temperature_hvac_mode.py](../tests/test_set_temperature_hvac_mode.py)
- [ ] **KEEP (9):** `test_over_climate_set_temperature_with_hvac_mode_turns_on_vtherm`, `test_over_climate_set_temperature_without_hvac_mode_stays_off`, `test_over_climate_set_temperature_with_hvac_mode_off_turns_off_without_sending_temp`, `test_set_temperature_rejects_unsupported_hvac_mode_without_side_effects`, `test_set_temperature_with_hvac_mode_respects_lock`, `test_set_temperature_with_hvac_mode_and_manual_override`, `test_set_temperature_with_hvac_mode_respects_open_window`, `test_over_switch_set_temperature_with_hvac_mode`, `test_over_valve_set_temperature_leaving_sleep_refreshes_central_boiler`

### [test_setpoint_modifier.py](../tests/test_setpoint_modifier.py)
- [x] **DELETE (1):** `test_without_modifier_mode_is_sent_first`
- [x] **ADAPT (1):** `test_coroutine_result_is_ignored`
- [ ] **KEEP (14):** `test_modifier_adjusts_regulated_temperature`, `test_modifier_not_configured_is_ignored`, `test_modifier_returning_none_keeps_temperature`, `test_faulty_modifier_does_not_break_regulation`, `test_invalid_result_is_ignored`, `test_is_configured_failure_is_isolated`, `test_several_modifiers_are_applied_in_order`, `test_temperature_not_sent_before_mode_when_device_is_on`, `test_modifier_temperature_sent_before_mode`, `test_modifier_not_called_before_mode_for_underlying_tracking`, `test_plain_thermostat_flow_is_unchanged`, `test_unconfigured_manager_flow_is_unchanged`, `test_other_plugin_flow_is_unchanged`, `test_hook_and_adjustment_are_used_with_a_configured_modifier`

### [test_start.py](../tests/test_start.py)
- [ ] **KEEP (8):** `test_over_switch_full_start`, `test_over_climate_full_start`, `test_over_4switch_full_start`, `test_over_switch_deactivate_preset`, `test_over_climate_deactivate_preset`, `test_over_switch_start_heating`, `test_over_climate_start_heating`, `test_over_valve_start_heating`

### [test_state_manager.py](../tests/test_state_manager.py)
- [ ] **KEEP (16):** `test_state_manager_create`, `test_vtherm_state_save_and_restor_newfmt`, `test_vtherm_state_save_and_restor_oldfmt`, `test_vtherm_restore_hvac_off_reason`, `test_init_presets_restores_visible_requested_preset_after_hidden_override`, `test_init_presets_does_not_invent_visible_preset_from_hidden_history`, `test_vtherm_energy_restore_from_specific_states`, `test_vtherm_energy_restore_from_root_level`, `test_vtherm_energy_restore_from_kilowatt_hours_is_converted_once`, `test_vtherm_energy_restore_keeps_the_previously_persisted_unit`, `test_vtherm_energy_unit_is_rewritten_after_loading`, `test_vtherm_energy_restore_invalid_unit_uses_configured_unit`, `test_vtherm_energy_restore_default_zero`, `test_state_manager_calculate_hvac_mode`, `test_state_manager_calculate_current_preset`, `test_state_manager_calculate_current_target_temperature`

### [test_swing_mode.py](../tests/test_swing_mode.py)
- [x] **ADAPT (2):** `test_over_climate_swing_horizontal_mode`, `test_over_climate_swing_mode`

### [test_switch_ac.py](../tests/test_switch_ac.py)
- [ ] **KEEP (1):** `test_over_switch_ac_full_start`

### [test_switch_keep_alive.py](../tests/test_switch_keep_alive.py)
- [x] **ADAPT (2):** `TestKeepAlive::test_switch_keep_alive_startup`, `TestKeepAlive::test_switch_keep_alive`
- [ ] **KEEP (8):** `test_switch_command_timestamps_actual_service`, `test_switch_command_timestamp_failures`, `test_keep_alive_renews_manager_grace`, `TestBackoffTimer::test_exponential_period_increase`, `TestBackoffTimer::test_the_upper_limit_option`, `TestBackoffTimer::test_the_lower_limit_option`, `TestBackoffTimer::test_initial_is_ready_result`, `TestBackoffTimer::test_in_progress_and_reset`

### [test_temp_number.py](../tests/test_temp_number.py)
- [x] **ADAPT (4):** `test_add_number_for_over_switch_use_central`, `test_add_number_for_over_switch_use_central_presets_and_restore`, `test_change_central_config_temperature`, `test_change_vtherm_temperature`
- [ ] **KEEP (6):** `test_add_number_for_central_config`, `test_add_number_for_central_config_without_temp`, `test_add_number_for_central_config_without_temp_ac_mode`, `test_add_number_for_central_config_without_temp_restore`, `test_add_number_for_over_switch_use_central_presence`, `test_change_vtherm_temperature_with_presence`

### [test_timed_preset.py](../tests/test_timed_preset.py)
- [ ] **KEEP (32):** `test_timed_preset_manager_init`, `test_timed_preset_manager_set_timed_preset`, `test_timed_preset_manager_invalid_preset`, `test_timed_preset_manager_invalid_duration`, `test_timed_preset_manager_cancel_timed_preset`, `test_timed_preset_manager_cancel_when_not_active`, `test_timed_preset_manager_refresh_state`, `test_timed_preset_manager_remaining_time`, `test_timed_preset_manager_custom_attributes`, `test_service_set_timed_preset_success`, `test_service_set_timed_preset_invalid_preset`, `test_service_set_timed_preset_invalid_duration`, `test_service_set_timed_preset_locked`, `test_service_cancel_timed_preset_success`, `test_service_cancel_timed_preset_locked`, `test_restore_state_with_active_timed_preset`, `test_restore_state_with_expired_timed_preset`, `test_restore_state_with_no_attributes`, `test_restore_state_with_inactive_preset`, `test_restore_state_with_missing_end_time`, `test_restore_state_with_missing_preset`, `test_restore_state_with_invalid_end_time`, `test_restore_state_with_none_attributes`, `test_hold_rejects_invalid_arguments`, `test_hold_blocks_expiration_until_last_release`, `test_hold_release_reschedules_future_expiration`, `test_hold_is_bounded_by_core_limit`, `test_hold_does_not_override_legacy_pause`, `test_hold_does_not_block_explicit_cancel`, `test_hold_intention_change_releases_without_synchronous_revert`, `test_hold_deferred_expiration_ignores_newer_preset`, `test_hold_stop_listening_cancels_hold_timers`

### [test_tpi.py](../tests/test_tpi.py)
- [x] **REWRITE (2):** `test_wrong_tpi_parameters`, `test_tpi_services_not_allowed_on_over_climate`
- [x] **ADAPT (2):** `test_tpi_calculation`, `test_prop_algorithm_thresholds`
- [ ] **KEEP (4):** `test_minimal_deactivation_delay`, `test_prop_algorithm_thresholds_hysteresis`, `test_service_set_tpi_parameters`, `test_service_set_tpi_parameters_keeps_the_running_thermostat`

### [test_tpi_class_isolation.py](../tests/test_tpi_class_isolation.py)
- [ ] **KEEP (2):** `test_identification_instances_do_not_share_their_grid`, `test_history_instances_do_not_share_their_sources`

### [test_tpi_history.py](../tests/test_tpi_history.py)
- [ ] **KEEP (8):** `test_coverage`, `test_short_events_are_not_missed`, `test_missing_and_nonoverlapping_histories`, `test_classic_tpi_only`, `test_invalid_minutes_window_and_safety`, `test_multiple_switches_use_vtherm_equal_power_convention`, `test_source_resolution_multiple_switches_and_unsupported_virtual`, `test_native_recorder_roundtrip`

### [test_tpi_identification.py](../tests/test_tpi_identification.py)
- [ ] **KEEP (8):** `test_known_model_and_chronological_validation`, `test_multi_resolution_and_structured_bootstrap`, `test_bootstrap_deterministic`, `test_gaps_windows_and_unknown_exclude_without_bridging`, `test_insufficient_cycles_and_history`, `test_nonphysical_model_rejected`, `test_ill_conditioned_model_rejected`, `test_fill_is_causal_elapsed_time_limited_and_unknown_invalidates`

### [test_tpi_identification_safety.py](../tests/test_tpi_identification_safety.py)
- [ ] **KEEP (15):** `test_invalid_derived_coefficients_are_not_returned`, `test_no_identification_without_excitation`, `test_optimizer_exception_is_not_an_analysis_crash`, `test_nonfinite_optimizer_result_is_refused`, `test_multiple_starts_must_not_disagree_strongly`, `test_thermal_parameter_near_bound_is_refused_even_if_coefficients_in_range`, `test_physical_simulation_recovers_parameters_or_refuses`, `test_degenerate_simulations_refuse_without_coefficients`, `test_bureau_failure_does_not_replace_or_abort_ols_analysis`, `test_missing_fresh_holdout_is_refused_before_optimization`, `test_one_converged_start_is_not_enough`, `test_validation_data_cannot_change_thermal_parameters`, `test_exact_service_limits`, `test_an_invalid_start_cannot_be_hidden_by_a_valid_one`, `test_public_analysis_does_not_run_or_expose_unvalidated_kalman`

### [test_tpi_regulation.py](../tests/test_tpi_regulation.py)
- [ ] **KEEP (7):** `test_inactive_options_and_residual_data_are_accepted`, `test_precise_refusals`, `test_native_handler_does_not_apply_continuous_learning_when_disabled`, `test_missing_runtime_information_is_never_assumed_inactive`, `test_adaptive_attempt_is_explicit_and_does_not_enable_write`, `test_contradictory_native_property_is_refused`, `test_loaded_native_entity_uses_effective_runtime`

### [test_tpi_valve_history.py](../tests/test_tpi_valve_history.py)
- [x] **ADAPT (1):** `test_hydronic_model_mismatch_never_certifies_a_pair`
- [ ] **KEEP (9):** `test_resolve_valve_command_and_reject_plain_climate`, `test_integrates_command_without_hvac_action_or_switch_fallback`, `test_invalid_command_is_not_zero_or_clipped`, `test_unavailable_or_nonheating_climate_is_excluded`, `test_no_backfill_from_future_command`, `test_recorded_valve_pipeline_recovers_known_linear_model`, `test_recorder_retains_attribute_only_valve_command_changes`, `test_constant_valve_command_cannot_identify_coefficients`, `test_valve_proxy_never_bypasses_required_exclusion_history`

### [test_under_state_manager.py](../tests/test_under_state_manager.py)
- [ ] **KEEP (5):** `test_manager_initial_empty`, `test_add_entities_and_state_tracking`, `test_on_change_callback_and_stop`, `test_get_state_unknown_but_found_in_ha`, `test_get_state_unknown_log_level`

### [test_underlying_hooks.py](../tests/test_underlying_hooks.py)
- [x] **ADAPT (1):** `test_valve_hook_not_called_for_seed_nor_direct_number_write`
- [ ] **KEEP (21):** `test_before_hvac_mode_called_before_the_service`, `test_before_hvac_mode_not_called_when_mode_already_set`, `test_before_hvac_mode_not_called_when_inhibition_blocks`, `test_before_hvac_mode_not_called_when_overpowering_refuses`, `test_before_hvac_mode_cause_underlying_tracking`, `test_valve_hook_order_at_underlying_turn_off`, `test_valve_hook_hvac_mode_off_of_the_vtherm`, `test_valve_hook_regulation_and_values`, `test_valve_hook_closing_degree_none_without_closing_entity`, `test_valve_hook_causes`, `test_valve_hook_called_for_recalibration`, `test_power_hook_two_switches`, `test_power_hook_stop_at_turn_off`, `test_power_hook_over_valve`, `test_power_hook_over_climate_valve`, `test_unconfigured_manager_receives_nothing`, `test_failing_is_configured_is_isolated`, `test_failing_hook_is_logged_and_core_command_is_sent`, `test_slow_hook_times_out_and_core_command_is_sent`, `test_manager_with_one_hook_only`, `test_no_plugin_no_error`

### [test_underlying_unavailable.py](../tests/test_underlying_unavailable.py)
- [ ] **KEEP (3):** `test_over_climate_underlying_unavailable`, `test_over_switch_underlying_unavailable`, `test_over_climate_not_initialized_has_no_unavailable_message`

### [test_unrecorded_attributes.py](../tests/test_unrecorded_attributes.py)
- [ ] **KEEP (3):** `test_base_thermostat_excludes_attribute_sections`, `test_over_climate_excludes_specific_sections`, `test_recorded_semantic_sections_are_kept`

### [test_valve.py](../tests/test_valve.py)
- [x] **ADAPT (1):** `test_over_valve_sleep_mode`
- [ ] **KEEP (5):** `test_over_valve_full_start`, `test_over_valve_regulation`, `test_bug_533`, `test_over_valve_command_receipts`, `test_over_valve_hvac_mode_change_forces_recalculation`

### [test_valve_write_hook.py](../tests/test_valve_write_hook.py)
- [ ] **KEEP (10):** `test_chain_order_and_modification`, `test_bounds_and_rounding`, `test_invalid_value_is_ignored`, `test_exception_is_isolated`, `test_handled_writes_nothing_and_updates_last_sent`, `test_repair_waits_settle_sec`, `test_settle_sec_is_reset_by_the_next_command`, `test_after_valve_command_fields_when_the_core_writes`, `test_not_called_when_the_gate_blocks_the_write`, `test_inhibition_resync_compares_with_the_final_value`

### [test_virtual_switch.py](../tests/test_virtual_switch.py)
- [ ] **KEEP (1):** `test_build_command`

### [test_window.py](../tests/test_window.py)
- [x] **REWRITE (2):** `test_window_action_eco_temp`, `test_window_action_frost_temp`
- [x] **ADAPT (1):** `test_window_bypass_reactivate`
- [ ] **KEEP (20):** `test_window_management_time_not_enough`, `test_window_management_time_enough`, `test_window_auto_fast`, `test_window_auto_fast_and_sensor`, `test_window_auto_auto_stop`, `test_window_auto_no_on_percent`, `test_window_bypass`, `test_window_auto_bypass`, `test_window_action_fan_only`, `test_window_action_fan_only_ko`, `test_bug_66`, `test_window_action_frost_temp_preset_change`, `test_window_action_frost_temp_temp_change`, `test_window_bypass_frost`, `test_window_action_turn_off_preset_change`, `test_window_action_turn_off_temperature_change`, `test_window_and_central_mode_heat_only`, `test_window_no_motion_absence`, `test_window_action_fan_only_ac_mode_uses_ac_preset_temp`, `test_window_action_frost_temp_fallback_to_eco_in_cool_mode`

### [test_window_feature_manager.py](../tests/test_window_feature_manager.py)
- [x] **ADAPT (5):** `test_window_feature_manager_post_init`, `test_window_feature_manager_refresh_sensor_action_turn_off`, `test_window_feature_manager_refresh_sensor_action_frost_only`, `test_window_feature_manager_sensor_event_action_turn_off`, `test_window_feature_manager_event_sensor_action_frost_only`
- [ ] **KEEP (8):** `test_window_feature_manager_create`, `test_window_sensor_removal_invalidates_pending_timer_from_bus`, `test_window_sensor_recreation_uses_directional_delay_from_bus`, `test_window_sensor_unusable_state_invalidates_callback_but_attributes_do_not`, `test_window_listener_restart_and_lifecycle_invalidate_callbacks`, `test_window_feature_manager_window_auto`, `test_window_feature_manager_restore_bypass_from_saved_state`, `test_window_feature_manager_restore_bypass_off_stays_off`

## Implementation log

Progress of the simplification pass, one entry per batch. The counts are the full
suite on the implementation branch, run in the project devcontainer.

- **1. Delete - done.** `test_pi_algorithm_light`,
  `test_without_modifier_mode_is_sent_first`,
  `test_second_startup_without_api_call_does_not_restore_again`, the duplicated
  OFF-to-ON motion parameter row, the five repeated `is_window_bypass`
  assertions and the repeated `off_sec == 180` assertion are removed. The
  retained pairs were run together with the removed ones before deletion.
  Touched modules: 169 passed. Full suite: 1 674 passed, 20 skipped.

- **2. Rewrite - done.** The eighteen rewritten definitions, one line each:
  - `test_auto_tpi_kint_does_not_collapse` and `test_auto_tpi_kext_converges`
    merge into `test_auto_tpi_learns_sane_coefficients`, four simulation cases
    instead of eight, each keeping both numeric bounds.
  - `test_window_action_eco_temp` and `test_window_action_frost_temp` merge
    into the parametrized `test_window_action_temp` (ids `eco_temp` and
    `frost_temp`), over one shared scenario of 366 lines.
  - `test_user_config_flow_over_switch` is replaced by a shared
    `_start_over_switch_flow()` and two tests,
    `test_user_config_flow_over_switch_menu_follows_the_configuration` and
    `test_user_config_flow_over_switch_with_central_config`. The permanent
    skip was hiding a stale expectation: the menu now also offers `lock` and
    `humidity`, and the second `configuration_not_complete` transition was
    outdated.
  - `test_user_config_flow_over_climate_valve` is split around
    `_start_over_climate_valve_flow()` into
    `test_user_config_flow_over_climate_valve_offers_the_expected_steps` and
    `test_user_config_flow_over_climate_valve_without_central_config`.
  - `test_wrong_tpi_parameters` builds the valid regulator directly and uses
    two `pytest.raises(TypeError)`; it is now synchronous and takes no fixture.
  - `test_quick_off_on_before_the_relay_confirms_turns_the_relay_back_on` gets
    a `SlowRelay.confirm(command=None)` so the late arrival reports the
    specific pending OFF, and asserts `is_device_active is False`.
  - `test_central_power_manager_power_event` and
    `test_central_power_manager_max_power_event` drive real state-change events
    through the registered listeners, with a `SheddingSchedulerSpy` replacing
    `async_call_later`, and assert the reservation reset and the single pending
    calculation of `refresh_state()`.
  - `test_auto_tpi_realized_power_integration` runs
    `scheduler._on_master_cycle_end()` after backdating the cycle start, so the
    completed cycles deliver the realized powers 0.0, 1.0 and 0.5.
  - `test_no_observation_before_initialization_nor_unconfigured` keeps the
    underlying uninitialized while a state arrives, then completes the
    initialization with a real HVAC mode and checks that only the following
    change is observed, and only by the configured manager.
  - `test_cycle_scheduler_cancel_on_remove` unloads the config entry while a
    partial cycle runs and asserts both handles are cleared and nothing is
    rescheduled; `test_cycle_scheduler_cancel_cycle_clears_the_running_handles`
    keeps the direct cancellation coverage.
  - `test_inverted_switch_follows_the_heating_demand` replaces the whole
    module and drives the physical switch from temperature changes only.
  - `test_bug_64` is parametrized on the safety default on percent and asserts
    the configured values, then the observable behaviour: a zero default turns
    the thermostat off with the safety reason, a non-zero default heats at that
    percentage, and a fresh temperature restores the regulation.
  - `test_valve_sends_the_previous_setpoint_when_forced` becomes three cases:
    an already received setpoint is not resent, a target the device rounds to
    the held setpoint is not resent, and a new setpoint is sent.
  - `test_explicit_humidity_updates_and_invalid_states` builds the three real
    VTherm types from their configuration entries and checks the published
    `current_humidity` attribute through valid, invalid and recovery states.
  - `test_tpi_services_not_allowed_on_over_climate` requires the
    `ServiceValidationError` of both the TPI parameter service and the auto-TPI
    service, with the message of each.

  Touched modules: 332 passed. Full suite: 1 673 passed, 19 skipped.

- **3. Adapt - done (35 of 35 bullets).** Each retained scenario now
  asserts the behaviour it claims:
  - `test_config_flow_main_power_unit_options_and_acceptance` runs the whole
    flow with a central configuration (the only way to reach `finalize`), keeps
    the schema option list and the default unit, and asserts the created entry
    carries the submitted unit and device power.
  - The four `test_check_initial_state_underlying_*` scenarios use
    `assert_not_awaited`/`assert_awaited_once` on every command entry point,
    with an explicit expected opening instead of a boolean call flag; one valve
    row was corrected (a 50% demand on a 10%-minimum valve opens to 50, not
    below the minimum).
  - `test_off_commanded_by_vtherm_honours_min_deactivation` keeps its scheduled
    end-of-ON phase and gains `test_off_command_then_restart_honours_min_deactivation`,
    which cancels the cycle and switches the relay off as the VTherm OFF path
    does before restarting.
  - `test_external_runtime_contracts.py` keeps a diagnostics snapshot across two
    state changes, requires exactly one observation per changed attribute (and
    none for an unchanged state), requires the internal fan command to be
    notified, and keeps the raw invalid value.
  - `test_presence_feature_manager_sensor_event` covers absent/present
    transitions, `test_ema.py` runs on a fixed clock, `test_auto_tpi_simulation`
    reports history only on failure and asserts convergence over the last ten
    cycles, `test_follow_device_changes_plugin.py` skips only when the plugin
    module is really absent, and the Auto TPI guard tests set every other
    prerequisite to an eligible value.

  - `test_overclimate.py::test_bug_82` really makes the underlying climate
    unavailable: the VTherm keeps its requested mode, is not reported active,
    emits neither a safety nor a mode event, and recovers when the climate
    answers again. The `should_climate_be_in_safety = False` guard of an
    over_climate VTherm is what the test pins.
  - `test_over_climate_regulation_limitations` spies
    `UnderlyingClimate.set_temperature`: each regulation above `dtemp` reaches
    the device, a regulation landing on the temperature already sent is dropped,
    and a regulation below `dtemp` leaves the device on its last setpoint.
  - `test_over_climate_valve_period_keeps_deferred_recalculate` captures the
    `async_call_later` callback and runs it, instead of calling `recalculate()`.
  - `test_over_valve_sleep_mode` now really exercises the COOL case: AC presets,
    a COOL regulation before sleeping, the switch to SLEEP, and the resume back
    to COOL with the cool preset temperature.
  - `test_update_central_boiler_state_multiple` replaces its seven fixed
    `asyncio.sleep(0.5)` with a bounded `wait_for_boiler()` helper on the count,
    the state and the total power.
  - `test_config_with_central_mode_none` is parametrized on `True`, `None` and an
    absent key, so the "default is controlled" rule of
    `BaseThermostat._is_central_mode` is covered both ways.
  - `test_power_feature_manager` sets the initial overpowering state explicitly
    and asserts the published state, the exact start/end event and the
    underlying turn-off, so each row verifies a transition instead of
    duplicating an input.
  - The remaining bullets strengthen `test_temp_number.py` (central versus local
    preset entities), `test_recalibrate_valves.py` (two calls before the lock is
    taken), `test_swing_mode.py` (the command reaches the underlying),
    `test_inhibition.py` (command payloads), `test_multiple_switch.py` (every
    recipient), `test_switch_keep_alive.py` and `test_underlying_hooks.py` (whole
    call sequences), `test_window*.py`, `test_tpi*.py`, `test_safety.py` and
    `test_open_window_algo.py`.

  Touched modules: 43 + 36 + 8 + 15 passed, then 281 passed on the ten modules
  of the batch. Full suite: 1 703 passed, 20 skipped.
