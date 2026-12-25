# Pitfalls

Durable traps that cost time and will bite again. One bullet each, by theme. Remove a bullet when the code no longer has the trap.

## Runtime and commands

- `CycleScheduler.start_cycle(force=False)` during a running switch cycle with a non-zero on time only stores the new parameters: a new `on_percent` applies at the next cycle end unless `force=True`.
- `UnderlyingSwitch.turn_on` / `turn_off` call `hass.services.async_call` directly; every command path that bypasses the common service helper must check `is_command_blocked` itself, or the inhibition gate is skipped.
- `update_states` and `async_control_heating` return early until the thermostat `is_ready`; changes made before startup completes are picked up only by `init_underlyings_completed`.
- `init_vtherm_links`, `init_vtherm_preset_with_central`, `notify_central_mode_change`, `get_climate_components_entities` and `async_migrate_auto_start_stop` select thermostats by the model of their device info, not by class: any climate entity with `model == DOMAIN` (plugin climates included) receives those calls. Read it through `commons.py::read_device_model`: the loops walk every climate entity of the instance, and `Entity.device_info` returns `_attr_device_info`, which is `None` for another integration's climate, a plain mapping for an integration that still uses one, and a `ChildDeviceInfo` without a `model` field for a sub device. Reading `.model` directly raises on the last two, and three of the five loops have no `try` around them.
- Home Assistant deprecates the non-native temperature members of `ClimateEntity` (`temperature_unit`, `current_temperature`, `target_temperature`, `target_temperature_high`/`low`). At each subclass creation, `migrate_deprecated_entity_members` reports the class unless it also provides the `native_*` member. Keeping the old name as a plain *attribute* while adding `native_*` silences the report but freezes internal reads on the attribute; the correct shape is the `native_*` property holding the logic and the contract name (when one is published) as a property delegating to it.
- Entity `unique_id` equals the config entry id; companion entities report a diagnostic category until their climate is found.
- Home Assistant changes an entity_id in place only for classes covered by `async_entity_id_changed`: every entity class of the integration that defines `async_added_to_hass` or `async_will_remove_from_hass` defines the hook too (`tests/test_entity_id_change.py` checks all of them). A re-added thermostat stays stopped (`remove_thermostat` ran, `async_startup` is not called again). Anything listening to another entity's entity_id must follow its renames (`base_entity.py::VersatileThermostatBaseEntity._listen_my_climate`; the boiler sensors are re-armed by the thermostat hook and the boiler manager by re-registration).
- A plugin entity attached to an existing VTherm device must use the actual registry device as `Entity.device_entry`; supplying its identifiers as `DeviceInfo` can create a separate device owned by the plugin entry.
- Core managers are named after the VTherm, so `get_feature_manager(key)` finds a core manager only through its class attribute `stable_name`. Declaring one changes the lookup result from `None` to the core manager: callers that read `None` as "no plugin" break if a core manager declares a plugin slot name unintentionally.
- A runtime write to `entry.data` reloads the thermostat (new entity, lost in-memory state: running cycle, sensor values, Auto TPI windows) unless it goes through `vtherm_central_api.py::async_update_entry_without_reload`; whoever writes without reload must also update the running objects that read the entry only at build time (e.g. `AutoTpiManager.set_configured_coefficients`).
- Cycle ends drift by milliseconds around their grid: an Auto TPI delay checked at cycle ends that equals a whole number of cycles must use `AutoTpiManager.cycle_tolerance_min`, otherwise it slips by one cycle about half the time.
- A non-blocking `hass.services.async_call` starts the service handler as an eager task, and coroutine state listeners start eagerly: code running from a timer or a task can run another integration's listener inside its own `await` of a command, before it records the new state. A decision such a listener can request must be scheduled (`eager_start=False`), as `CentralBoilerDecision.request_decision` does.
- Turning the central boiler feature off does not reset `FeatureCentralBoilerManager`: `binary_sensor.py` calls its `post_init` only when the feature is on, so the manager keeps its previous commands, `is_configured` and readiness; `init_vtherm_links` restarts its listeners and keep-alive, which keeps resending the last command until the feature is turned on again or Home Assistant restarts.
- `FeatureSafetyManager.refresh_state` never sets safety for `over_climate` (`should_climate_be_in_safety` stays false) although the state manager has a branch for it.
- `VersatileThermostatAPI.remove_entry` drops the whole `hass.data[DOMAIN]` (`log_handler` included) once the last entry is unloaded with no plugin registered and no YAML global config, and a config entry reload never re-runs `async_setup`: anything created there must also be restored by `async_setup_entry`. The log collector is re-attached from `VThermLogger._collector` instead of being recreated, so its buffer survives the reload; its HTTP download endpoint is registered in `async_setup` only, because `HomeAssistantView.register` goes to `router.add_route` and aiohttp raises `RuntimeError` on a duplicate route rather than ignoring it.

## Configuration

- `translations/en.json` is the only translation source (there is no separate strings file). A config step must be added under both `config.step` and `options.step`.
- `clean_central_config_doublon` deletes from a thermostat using a central group every key of the matching `STEP_CENTRAL_*` schema. A new inheritable option must be in that schema; an option that must stay local needs `excluded_keys` (as `CONF_POWER_UNIT`).
- `merge_user_input` removes any key of the submitted schema left out by the user: an `Optional` field with a `default` can never be cleared, and a key shared by a step and its `spec_*` variant is dropped when the active schema lacks it.
- Home Assistant validates the submitted `user_input` against a step's `data_schema` *before* running the step handler and raises `InvalidData` (with `schema_errors`) instead of returning a form: a `vol.Range` or `vol.In` constraint never reaches `generic_step`, so its `errors["base"] = "unknown"` path stays silent and a test must assert `pytest.raises(InvalidData)`. Constraints that a stored entry can also violate (an entry edited outside the flow) still need a sanitising read at entity construction.
- `async_migrate_entry` runs cumulative `if version <= N` blocks (major * 100 + minor). A bump needs a new block, a raised `CONFIG_MINOR_VERSION` and the version assertion in `tests/test_migration.py` updated. A stored version newer than the code is not guarded.

## Attributes and diagnostics

- `documentation/en/base-attributes.md` documents configuration fields, not state attributes. State attributes are in the reference doc and in `BaseThermostat.update_custom_attributes`.
- Feature managers publish their sections only when the feature is configured: a missing section in `specific_states` is not a bug.
- Attributes of external feature managers are collected with `getattr(manager, "add_custom_attributes", None)` in `BaseThermostat.update_custom_attributes`; the method is not part of the `vtherm_api` interface, so a misspelled method in a plugin fails silently.

## Tests

- Never run pytest with `-p no:logging`: many tests use `caplog`.
- Tests that start cycles or timers need `expected_lingering_tasks` / `expected_lingering_timers` parametrized to true.
- The VTherm API singleton is reset after every test (`isolate_singleton_state`); CI runs tests in parallel with a short per-test timeout, so tests must not depend on order or wall-clock time.
- Home Assistant's loader logs one WARNING "We found a custom integration" per custom integration and hass instance; with test order it lands in the setup or in the call phase of `caplog`. A test asserting no warning ignores exactly that record (`tests/test_central_boiler_decider.py::_vt_warnings`).
- The tests import `pytest_homeassistant`; install exactly from `requirements_test.txt`, not a differently named Home Assistant test package.

## Release and CI

- The release workflow writes the release tag into `manifest.json` `version`: the tag is the shipped version.
- The formatting step of the pull-request and push workflows rewrites files instead of checking them, so it never fails on style. The test gate is `.github/workflows/testus.yaml` (full suite, `-n auto --timeout=9`, on pull requests and push to `main`); only the duplicate `tests` job of `pull.yml` is disabled.
- Nothing in CI checks translation keys or documentation parity across languages; several languages lag behind `en`.
