# Proposal

## Why

Six tests fail on this branch after the rebase onto the current main, and the unit-test job of the pull request (PR #2325) is red on them. They fail because the tests are out of date, not because the product misbehaves:

- Four restart tests drive the core auto-start/stop manager, which main moved into plugins: `auto_start_stop_manager` is `None` when no plugin is registered, so the helper that patches its `refresh_state` raises.
- Two auto-regulation tests expect a separate `set_hvac_mode` when a thermostat leaves `fan_only` or `dry` for `cool`. Since the mode travels as `hvac_mode` of the next `set_temperature`, that call no longer exists by design.

## What Changes

This change fixes tests only. The product behavior and the specs are unchanged.

- `tests/test_overclimate_restart_commands.py`: a minimal fake auto-start/stop manager and its factory, registered under the stable plugin name before the thermostat is created; the helper that stops then restarts the thermostat drives the fake instead of patching a manager that does not exist.
- `tests/test_auto_regulation.py`: back to `cool`, the test expects no separate `set_hvac_mode` and one `set_temperature` that carries `hvac_mode: cool`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No requirement changes: the change sets `skip_specs: true`.

## Impact

- Tests only: the two files above. No change under `custom_components/`, `documentation/` or `.agents/`.
- Expected result: no failing test in the suite.
- Existing upstream test files are not touched, and no test file imports from another one.
