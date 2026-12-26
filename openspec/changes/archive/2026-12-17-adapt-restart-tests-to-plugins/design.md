# Design

## Context

See proposal.md for motivation.

- Auto-start/stop is owned by a plugin. A thermostat resolves it with `get_feature_manager` under the stable name `CONF_AUTO_START_STOP_STABLE_NAME`; without a registered plugin the manager is `None`.
- A plugin manager is registered by a factory (`supports`, `create`) passed to `VersatileThermostatAPI.register_feature_manager` before the thermostat is created. The thermostat reads `is_auto_stop_detected`, `stop_mode` and `keep_regulating_when_stopped` from it and calls `refresh_state` on each cycle.
- `tests/test_keep_regulating_when_stopped.py` already holds such a fake (`want_stop`, applied by `refresh_state`).
- Restart tests of this branch use `started_vtherm` (creates the thermostat) then `auto_stop_then_auto_start`, which patched `manager.refresh_state` to keep a detection flag set by the test.
- The over_climate restart now sends one `set_temperature` that carries `hvac_mode`. The auto-regulation test for `fan_only` and `dry` was written when `set_hvac_mode` was always a separate call.

## Goals / Non-Goals

**Goals:**
- The six tests pass and still assert the product behavior they were written for: a single combined command at the auto-start; at the 2 s check, `set_hvac_mode` then `set_temperature`, both awaited; no `set_temperature` in `fan_only` or `dry`.
- A mutant that removes the `fan_only`/`dry` block of `UnderlyingClimate.set_temperature` makes the auto-regulation test fail.

**Non-Goals:**
- Any change to product code, specs or documentation.
- Editing the tests of other files, or sharing test helpers between files.

## Decisions

**1. Copy a minimal fake manager into the restart test file.**
The fake keeps what the thermostat reads (`want_stop`, `refresh_state`, `refresh_and_update_if_changed`, `reset_switch_delay`, `is_auto_stop_detected`, `stop_mode` off, `keep_regulating_when_stopped` false, `is_configured`, `is_detected`, `post_init`, `start_listening`) and nothing more. Its factory is registered under the stable name before the thermostat exists, because the managers are built at creation.
Alternative rejected: import the fake from `test_keep_regulating_when_stopped.py`. Test files are independent modules owned by upstream; an import couples this branch to a file it does not own and breaks when upstream renames it.
Alternative rejected: patch `auto_start_stop_manager` with a mock on the thermostat. The thermostat also reads the manager through `get_feature_manager`, so a partial mock hides real wiring and breaks again with the next refactor.

**2. Drive `want_stop` instead of patching `refresh_state`.**
The helper sets `want_stop` and forces a state update, as a plugin deciding on its own would. The assertions are unchanged, because the behavior under test is the restart commands, not the detection.
Alternative rejected: keep patching `refresh_state` on the fake. It would work but repeats the indirection the fake already offers.

**3. Replace the last two assertions of the auto-regulation test.**
Back to `cool`, the test asserts that no separate `set_hvac_mode` was sent and that a `set_temperature` whose data contain `hvac_mode` equal to `str(VThermHvacMode_COOL)` was. The earlier checks (no `set_temperature` in `fan_only`/`dry`, a direct call is blocked) stay as they are.
Alternative rejected: delete the last block of the test. It is the only check that the thermostat resumes sending after `fan_only`/`dry`, so it is rewritten.
Alternative rejected: make the product send a separate `set_hvac_mode` again to satisfy the old test. It would undo the reason for the pull request.

## Risks / Trade-offs

- [The copied fake drifts from the contract of the plugin API] → It is minimal and every member it defines is read by the thermostat, so a contract change makes the restart tests fail loudly.
- [The new assertion depends on the order of the commands] → It asserts the presence and content of the calls, not their order, and the restart tests cover the ordering.
