# Plugin API (`vtherm_api`)

Contracts between VT and its plugins. The `vtherm_api` package (separate repository, published on PyPI) owns the contracts; VT implements the core side. Read this before touching a contract, a hook call site, or extracting a feature (`workflows/plugin-extraction.md`).

## Purpose and rule

- VT favors moving features out of the core into plugins. The core keeps only generic contracts and hooks: no code path specific to one plugin.
- Plugins use only the public runtime surface (protocols below). They never import VT modules (`custom_components/versatile_thermostat/...`) and never touch private attributes (`_underlyings`, `_managers`, `_entry_infos`...). A missing accessor is a contract gap: add it to `vtherm_api` first.
- The core never imports a plugin. It discovers plugins only through the registries of `VThermAPI` and detects optional capabilities with `getattr`/`hasattr` on the registered object.
- Every call into plugin code is guarded in the core: exception logged, never propagated, the core value or command wins.

## Dependency and versioning

- VT `manifest.json` `requirements` lists `vtherm_api>=<minimum>` (the minimum version in `manifest.json`); `requirements_dev.txt` pins the same minimum. Raise it in both when the core starts to need a newer contract.
- `custom_components/versatile_thermostat/vtherm_central_api.py::VersatileThermostatAPI` extends `VThermAPI` (central config, central power and boiler managers). `hass.data[DOMAIN][VTHERM_API_NAME]` holds one instance; the class that calls `get_vtherm_api(hass)` first builds it, so VT must be set up before plugins (plugins declare `dependencies: ["versatile_thermostat"]`).
- The API instance carries the registries. VT drops it with the last config entry only when no feature manager or algorithm is registered and no YAML global config was read (`VersatileThermostatAPI.remove_entry`); plugins re-register when VT rebuilds it.
- Plugin manifests: all example plugins declare `dependencies: ["versatile_thermostat"]`. One lists `vtherm_api>=<minimum>` in `requirements`; two rely on the version VT brings. A plugin needing a recent contract must declare its own minimum.
- The package version is `__version__` in its `__init__.py`; releases are tags of that version, published to PyPI by a workflow. Versions are immutable.
- Compatibility rules (package tests and docs): plugin-implemented protocols stay backward compatible (a plugin written against an older version must keep importing and registering); new capabilities are separate optional protocols detected with `hasattr`/`isinstance`, never new required members of an existing plugin-side protocol. The core-provided runtime protocol may grow in a minor version (new members the core implements). Enum values (`ValveCommandCause`, `PowerCommandKind`, `EventType`) may grow in a minor version: plugin code must ignore unknown values.
- The core calls an optional capability only when the plugin object has it AND (for feature managers) `is_configured` is True.
- The local checkout of the package can lag behind the released tag. Check the pinned version before assuming a contract exists.

## Registry facade: `VThermAPI` (`vtherm_api.py`)

| Call                                                                                                                                                                   | Who                             | Meaning                                                    |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------- | ---------------------------------------------------------- |
| `VThermAPI.get_vtherm_api(hass=None)`                                                                                                                                  | plugin, core                    | singleton accessor (None until a hass is known)            |
| `register_prop_algorithm(factory)` / `unregister_prop_algorithm(name)` / `get_prop_algorithm(name)` / `list_prop_algorithms()`                                         | plugin registers, core reads    | proportional algorithm factories by name                   |
| `register_feature_manager(factory)` / `unregister_feature_manager(name)` / `get_feature_manager(name)` / `list_feature_managers()` / `get_feature_manager_factories()` | plugin registers, core iterates | feature manager factories, sorted by name                  |
| `set_inhibition(entity_id, stop_underlyings)` / `unset_inhibition(entity_id)` / `is_inhibition_started(entity_id)`                                                     | plugin                          | inhibition facade                                          |
| `register_ui_plugin(...)` / `unregister_ui_plugin(id)` / `get_ui_plugins()`                                                                                            | plugin registers                | dashboard UI plugin declarations                           |
| `register_central_boiler_decider(decider) -> remove` / `get_central_boiler_decider()` / `request_central_boiler_decision()`                                             | plugin registers, core reads    | the single central boiler decider (see its contract)       |
| `link_to_vtherm(vtherm, plugin_entity_id)` / `register_manager(manager)`                                                                                               | plugin                          | older path for plugin climate entities (see PluginClimate) |
| `now`, `hass`                                                                                                                                                          | both                            | clock (overridable in tests) and hass                      |

- Registration happens in the plugin's `async_setup`/`async_setup_entry`, idempotently (check `get_*(name)` first), and unregistration in `async_unload_entry`.
- Consumers in VT: `base_thermostat.py::BaseThermostat._load_external_feature_managers` (feature managers), `thermostat_prop.py::ThermostatProp._init_algorithm_handler` (algorithms), `inhibition_manager.py` and `base_thermostat.py::async_set_inhibition` (facade targets).

## Contracts

### Proportional algorithm (`interfaces.py`)

- Plugin implements `InterfacePropAlgorithmFactory` (`name`, `create(runtime)`) and `InterfacePropAlgorithmHandler` (`init_algorithm`, `async_added_to_hass`, `async_startup`, `remove`, `control_heating`, `on_state_changed`, `on_scheduler_ready`, `should_publish_intermediate`).
- Selection: the thermostat's proportional function name is looked up in the registry (TPI is built in and never looked up). `ThermostatProp._init_algorithm_handler` calls `factory.create(self)` then `init_algorithm()`. If the factory is not registered yet it retries in `ThermostatProp.async_startup` (after Home Assistant started) and raises `ValueError` if still missing.
- Lifecycle calls: `async_added_to_hass` and `async_startup` from the thermostat's same-named methods; `on_scheduler_ready(scheduler)` when the cycle scheduler is bound (`ThermostatProp._bind_scheduler`); `control_heating(timestamp, force)` each control cycle; `on_state_changed(changed)` from `ThermostatProp.update_states` on every update; `remove()` from `remove_thermostat`; `should_publish_intermediate()` read in `BaseThermostat.async_control_heating`.
- The handler gets the runtime view and drives the thermostat through `cycle_scheduler.start_cycle`, `async_underlying_entity_turn_off`, `async_control_heating`.

### Feature manager (`interfaces.py`)

- Plugin implements `InterfaceFeatureManagerFactory` (`name`, `supports(runtime)`, `create(runtime)`) and `InterfaceFeatureManager` (`post_init`, `start_listening`, `stop_listening`, `refresh_state`, `restore_state`, `add_listener`, `is_configured`, `is_detected`, `name`, `hass`). Optional by convention, not in the protocol: `add_custom_attributes(attrs)` (the core calls it with `getattr`), used to publish attributes.
- Creation: `BaseThermostat._load_external_feature_managers` runs at the end of `post_init` and during `async_startup`. `VersatileThermostatAPI.register_feature_manager` also schedules attachment on already started thermostats; only the missing managers are started and the thermostat is not reloaded. Per factory: `supports(thermostat)`, `create`, `post_init(entry_infos)`, then registration in `_managers`, `_external_managers` and a stable-name index.
- Calls on every manager (internal and external): `start_listening` (startup), `restore_state(old_state)` (restore), `stop_listening` (unload), `refresh_state()` (startup and every control cycle, external managers refreshed after the regulation and before state publication; not during the safety early exit of over_climate, unverified), `add_custom_attributes` (attribute build). The bool returned by `refresh_state` is ignored for external managers.
- Lookup by stable name: runtime `get_feature_manager(name)` returns the manager built by the factory of that name, else a core manager whose class attribute `stable_name` (`BaseFeatureManager`) equals it. `prop_handler_tpi.py` reads `is_detected` of the external manager named `heating_failure_detection` (`HEATING_FAILURE_DETECTION_STABLE_NAME`); `BaseThermostat.auto_start_stop_manager` resolves the external manager named `auto_start_stop` (constant `CONF_AUTO_START_STOP_STABLE_NAME` in `const.py`), returning `None` when no plugin is attached.
- Time-based state must use the runtime `now` clock, never a wall clock.
- Optional capability protocols (a manager implements only the ones it needs):

| Protocol (module)                                                | Method                                                                                              | Called by the core                                                                                                        | Contract                                                                                                                                   |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `InterfaceSetpointModifier` (`setpoint_modifier.py`)             | `adjust_regulated_temperature(desired, regulation_step, command_cause) -> float \| None`            | `thermostat_climate.py::ThermostatOverClimate._adjust_regulated_temperature` (also `_before_underlying_hvac_mode_change`) | sync, chained in registration order, after self-regulation and before offset, rounding and delta filter; `None` or invalid keeps the value |
| `InterfaceUnderlyingHvacModeHook` (`underlying_hooks.py`)        | `async_before_underlying_hvac_mode(climate_entity_id, hvac_mode, current_hvac_mode, command_cause)` | `underlyings.py::UnderlyingClimate` via `BaseThermostat.async_before_underlying_hvac_mode`                                | notification before `climate.set_hvac_mode`, only if the command is really sent                                                            |
| `InterfaceValveCommandHook`                                      | `async_after_valve_command(command: ValveCommand)`                                                  | `underlyings.py::UnderlyingValveRegulation` via `BaseThermostat.async_after_valve_command`                                | notification after opening/closing degrees were sent                                                                                       |
| `InterfaceUnderlyingPowerHook`                                   | `async_on_underlying_power(command: UnderlyingPowerCommand)`                                        | `cycle_scheduler.py::CycleScheduler._fire_underlying_power` via `BaseThermostat.async_on_underlying_power`                | per underlying at cycle start, valve update, stop; use the command timestamps, not the reception time                                      |
| `InterfaceCalibrationOffsetModifier` (`calibration_modifier.py`) | `adjust_calibration_offset(request) -> float \| None`                                               | no consumer in the core                                                                                                   | chained, sync, before the offset is compared and written                                                                                   |
| `InterfaceValveWriteHook` (`valve_write.py`)                     | `async_before_valve_write(request) -> ValveWriteDecision \| None`                                   | no consumer in the core                                                                                                   | can change or take over the valve write; `ValveCommandCause.RECALIBRATION` and `ValveCommand.written_by_plugin` also have no producer yet  |

- Async hooks are awaited one manager after the other by `external_manager.py::ExternalManager._call_hook` under `asyncio.timeout(UNDERLYING_HOOK_TIMEOUT_SEC)` (10 s, in `vtherm_api/const.py`); a timeout or exception is logged and the core command still goes out. Hooks must return quickly and start long work in a task. Before-command hooks are skipped while inhibition blocks the command; induced-command reports can describe that block.

### Observations, demands and expiration holds

- Optional `InterfaceVariationRuntime`: requested target/preset and intention revision. `vtherm_state.py::VThermState` advances the revision on actual field changes, not `force_changed`; `BaseThermostat.post_init` binds the requested state's revision listener after rebuilding the state manager.
- Optional `InterfaceUnderlyingDiagnosticsRuntime`: `underlying_diagnostics` returns copied climate facts, empty for other underlying types. `underlying_facts.py` constructs diagnostics and observations without exposing underlying objects.
- `InterfaceUnderlyingObservationHook.async_on_underlying_observed`: delivered attribute changes, filtered context, send references and revision, after normal climate handling. Initial cached states are excluded; removal/unavailability remain observable during recalibration and handler errors.
- `external_demand.py::async_apply_external_demand` implements `InterfaceExternalDemandRuntime`. It validates readiness, bounds, offered modes, revision and exclusive-operation admission, then uses the existing state and manual-override engines. Application failure restores requested/effective and timed state only if no newer intention has superseded it. Device service failure is a command report, not a rejected intention.
- Plugin demands explicitly use the **automation lock**, not the user context retained on the HA entity. A target-only demand preserves OFF. An equal target can still have manual preset effects.
- `InterfaceExternalCommandHook`: accepted-command notifications distinguish user/internal source and plugin origin; automatic fan adjustments are internal, not user gestures.
- `operation_context.py` binds origin/demand ID to one thermostat and owning task. TRV resend and delayed regulation explicitly restore the captured context; unrelated tasks cannot inherit it.
- `underlying_command.py` reports induced climate attempts after the normal service gate: SENT, ALREADY_IN_PLACE, BLOCKED, SHED, FAILED. Ordinary commands are unreported. Reports cannot enforce a strict pre-send budget; overshoot is accepted. A value already held by the device updates the send reference.
- `InterfacePresetExpirationHold`: opaque independent tokens, finite positive duration capped by the core, original expiration date unchanged. The last release reconciles expiry; intention changes and unload cancel holds. Expiration notification cannot perpetually re-hold the same expiry. Generic holds coexist with the legacy pause.
- Current-state developer reference: `documentation/tech-docs/external-demand-runtime.md`. Contract tests: `tests/test_external_runtime_contracts.py`, `tests/test_timed_preset.py`.

### Cycle scheduler and command receipt (`interfaces.py`, `command_receipt.py`)

- `InterfaceCycleScheduler` is the core-provided scheduler given to the handler in `on_scheduler_ready`: `is_cycle_running`, `register_cycle_start_callback`, `register_cycle_end_callback`, `start_cycle(hvac_mode, on_percent, force)`, `cancel_cycle()`. Implemented by `cycle_scheduler.py::CycleScheduler`.
- `InterfaceCommandReceiptScheduler` extends it (optional): `is_valve_mode`, `register_command_receipt_callback(cb) -> remove_fn`, and `start_cycle(..., *, request_id=None)`. The scheduler echoes the opaque `request_id` in an `AppliedCommandReceipt` (`kind`, requested and applied on-percent, on/off times, cycle timestamps, `is_repeat`, `alterations`) for each command it really applies. A plugin detects it with `isinstance(scheduler, InterfaceCommandReceiptScheduler)`. Receipts describe scheduler commands, not measured power; cancellation, OFF and shedding are not receipts.

### Inhibition (`inhibition.py`, `VThermAPI`)

- A plugin owns detection and policy and calls `await api.set_inhibition(entity_id, stop_underlyings)` / `unset_inhibition(entity_id)`; `is_inhibition_started` tells whether the thermostat restored its state at startup (before that both raise `InhibitionNotStartedError`).
- The facade finds the climate entity and calls `async_set_inhibition` / `async_unset_inhibition` on it (`base_thermostat.py`), delegated to `inhibition_manager.py::InhibitionManager`, which owns the state, the command gate on all underlying commands and the effective HVAC resolution. Internals: `documentation/tech-docs/inhibition_manager.md`.

### Plugin climate (`plugin_climate.py`, `interfaces.py::InterfaceThermostat`)

- `PluginClimate` is a helper for a plugin that is itself a climate entity (device model = VT domain) following one VTherm. `link_to_vtherm(vtherm)` subscribes it to every `EventType` on the bus and filters by the linked entity id; subclasses override `handle_<event>`; `call_linked_vtherm_action(name, data)` calls a `climate` service on the linked entity.
- Event source in VT: `base_thermostat.py::BaseThermostat.send_event` -> `const.py::send_vtherm_event` (payload gets `entity_id`, `name`, `state_attributes`). The event types and their values are the `EventType` enum in `vtherm_api/const.py` (imported by VT `const.py`). VT does not import `PluginClimate`.

### Central boiler decider (`vtherm_api/central_boiler.py`)

- Plugin implements `InterfaceCentralBoilerDecider.decide_central_boiler(request) -> bool | None`: synchronous, answered from memory, never requesting a decision or registering from inside (VT refuses a request made while the decider answers: `RuntimeError`, the thresholds decide). `CentralBoilerDecisionRequest` carries `threshold_decision` (the threshold rule now) and `is_on` (last state the core applied, `None` while unknown). True / False replace the threshold rule; `None`, an `Exception` or a non-bool leave it to the thresholds (logged). Only `Exception` is caught, as for every plugin call.
- One decider for the installation. `register_central_boiler_decider` returns its remover (no unregister method) and raises `CentralBoilerDeciderNotSupportedError` (plain `VThermAPI`, e.g. an API built by a plugin set up before VT), `TypeError`, or `CentralBoilerDeciderAlreadyRegisteredError`; `request_central_boiler_decision` also raises `CentralBoilerDeciderNotConfiguredError` (no boiler command, or the central configuration unloaded). A plugin registers as the last step of its setup and passes the remover to `entry.async_on_unload`.
- Core side: `central_boiler_decision.py::CentralBoilerDecision` (the manager's `decision`) implements `InterfaceCentralBoilerRuntime` and is returned by `VersatileThermostatAPI._get_central_boiler_runtime` (`None` in `VThermAPI` = not supported). `FeatureCentralBoilerManager.calculate_central_boiler_state` and `_activate_later` call `decision.decide()`; the commands, activation delay, keep-alive (never asks the decider), binary sensor and events stay in the core. The `NEW EVENT` log message ends with `- decided by <module>.<class>` when the decider's answer was applied.
- Registration, removal and requests only schedule a decision (`eager_start=False`), never run it inside the call (see `pitfalls.md`). The facade checks the event loop thread first, so Home Assistant's report names the plugin (it names the integration frame closest to the check). An answer is applied only if the same decider is still registered when it returns. While the central configuration is unloaded a registered decider is not asked and `decide()` returns the state the core last applied (`None` while unknown), so the boiler is not switched; `post_init` marks it loaded again.

### Logging (`log_collector.py`) and constants (`const.py`)

- Every VT module and plugin gets its logger from `get_vtherm_logger(__name__)`; its ring-buffer collector feeds log export. `write_event_log(logger, vtherm, message)` writes the highlighted event line. `async_export_logs`, `async_register_log_download_endpoint` and `VThermLogHandler` are used by `__init__.py`.
- `const.py`: `DOMAIN`, `VTHERM_API_NAME`, `EventType`, `get_tz`, `NowClass` (test clock), `UNDERLYING_HOOK_TIMEOUT_SEC`. `commons_type.py::ConfigData` is the merged-configuration type.

### UI plugin registry (`ui_plugin.py`)

- Passive registry of dashboard declarations (`UiPlugin`: id, JS module URL, dashboard version constraint, `requires`, `load_after`, `load_before`); the dashboard interprets them. No consumer in VT python (the dashboard is a separate project; its use of the registry is unverified).

## Runtime surface VT exposes (`InterfaceThermostatRuntime`)

Implemented by `BaseThermostat` and its subclasses; the object handed to factories (`supports`/`create`). Grouped:

- Identity and config: `hass`, `entity_id`, `name`, `unique_id`, `entry_infos` (merged config, read-only), `has_prop`, `has_valve_regulation`.
- State: `requested_hvac_mode`, `vtherm_hvac_mode`, `vtherm_hvac_modes` (core mode objects, compare as strings), `hvac_action`, `hvac_off_reason`, `current_temperature`, `current_outdoor_temperature`, `target_temperature`, `regulated_target_temperature`, `last_temperature_slope`, `on_percent`, `is_device_active`, `is_overpowering_detected`, `now` (shared cycle clock).
- Underlyings (typed views only): `valve_diagnostics` (`ValveDiagnosticState`), `underlying_fan_modes`, `cycle_min`, `minimal_activation_delay`, `minimal_deactivation_delay`, `prop_algorithm`, `cycle_scheduler`.
- Actions: `async_set_underlying_fan_mode`, `async_underlying_entity_turn_off`, `async_control_heating`, `async_request_state_refresh` (call on transitions, not per cycle), `update_custom_attributes`, `async_write_ha_state`, `send_event(event_type, data)`, `get_feature_manager(name)`.
- `InterfaceTemperatureTimestampRuntime` (optional extension): `last_temperature_measure`, `last_ext_temperature_measure`; freshness clocks, not observation times. Judging sensor health stays VT's job.
- The core-side inhibition entry points (`async_set_inhibition`, `async_unset_inhibition`, `is_inhibition_started`) are not part of the runtime protocol; the facade reaches them on the climate entity.
- Adding a member: add it to the protocol in `vtherm_api` (minor release), implement it in `BaseThermostat`, raise the minimum in `manifest.json` and `requirements_dev.txt`.

## Plugin kinds that exist

| Kind                   | Contract used                                                                                  | Registration                 | Examples (generic)                                                                         |
| ---------------------- | ---------------------------------------------------------------------------------------------- | ---------------------------- | ------------------------------------------------------------------------------------------ |
| Proportional algorithm | `InterfacePropAlgorithmFactory/Handler`, runtime, `InterfaceCycleScheduler`, optional receipts | `register_prop_algorithm`    | an advanced PI controller with a learned room model; an adaptive TPI; an on/off hysteresis |
| Feature manager        | `InterfaceFeatureManagerFactory/Manager` plus optional hooks and modifiers                     | `register_feature_manager`   | features extracted from the core (auto-start/stop), device-quirk workarounds, diagnostics  |
| Inhibition provider    | `set_inhibition` facade                                                                        | calls on `VThermAPI`         | a plugin that suspends control of the underlyings                                          |
| Plugin climate         | `PluginClimate`, `link_to_vtherm`                                                              | climate entity of the plugin | a climate that replicates or mirrors a VTherm                                              |
| Dashboard UI plugin    | `register_ui_plugin`                                                                           | `VThermAPI`                  | dashboard cards and schedulers                                                             |
| Central boiler decider | `InterfaceCentralBoilerDecider`                                                                | `register_central_boiler_decider` | a plugin weighing room demands or a heat-source schedule to switch the boiler          |

All example plugins are separate integrations with a config flow, a `dependencies: ["versatile_thermostat"]` manifest, a `factory.py` (factory class), a `handler.py` (algorithm) and a per-VTherm configuration entry keyed by the VTherm `unique_id` beside an optional global entry.

## How to externalize a feature

1. Define the boundary: what the feature reads (runtime members), what it writes (actions, events, attributes), what the core must still do without it.
2. Contract first, in `vtherm_api`: reuse an existing protocol; otherwise add the smallest generic one (optional protocol for an action hook, new runtime member for a missing read). Document it in the package docs, test it with plugin-style doubles and a backward-compatibility test; release a minor version.
3. Core hook, generic: call it only on configured managers, guard exceptions and timeouts, never name the plugin. Prefer a stable manager name looked up through `get_feature_manager` over a feature-specific field. Raise the `vtherm_api` minimum in `manifest.json` and `requirements_dev.txt`.
4. Plugin package: factory (`name`, `supports`, `create`), manager, config flow (global plus per-VTherm entries), entities, translations; idempotent registration in setup and unregistration in unload; reload only the affected VTherm on option change. Config resolution during transition: plugin value first, then legacy core keys read through `entry_infos`.
5. Tests on both sides: package contract tests; core tests with a fake factory/manager (`tests/test_external_feature_manager.py`, `tests/test_underlying_hooks.py`, `tests/test_inhibition.py` are the models); plugin tests against the public protocols only. Core and plugin suites must pass independently.
6. Transition, then removal: while the core feature stays, an external manager of the same stable name takes precedence. Remove the core code, constants, config steps, translations and tests together, with an explicit migration path for persisted settings and entities.
7. Docs in every language point to the plugin; release notes record the move.

## Current externalization work

- Auto-start/stop: externalized to the `vtherm_auto_start_stop` plugin; no core implementation remains. The core keeps only the `auto_start_stop` slot (`BaseThermostat.auto_start_stop_manager`), state arbitration (`StateManager.calculate_current_hvac_mode`), optional hooks (`reset_switch_delay`, `refresh_and_update_if_changed`, `refresh_state`), the runtime members `vtherm_hvac_modes` and `async_request_state_refresh`, and the v2.6 migration cleaning legacy keys and orphan core entities. The external manager may expose `keep_regulating_when_stopped` (read with `getattr`, missing = False): while the thermostat is off with the auto-start/stop off reason, `ThermostatOverClimate._send_regulated_temperature` then calculates the regulation without sending it or calling setpoint modifiers, and forces the first send after the restart. Fan-only and dry stop modes are not concerned.
- Heating-failure detection: an external plugin supplies the manager and binary sensor. The TPI handler reads its failure state through `get_feature_manager`, and `valve_diagnostics` exposes valve data to external managers.
- Auto-fan: an external plugin provides the fan selection policy. The core exposes `regulated_target_temperature`, `underlying_fan_modes` and `async_set_underlying_fan_mode` through the runtime, retains generic manual fan control and refreshes external feature managers.
- Contracts published but not consumed by the core: calibration offset modifier, valve write hook, recalibration cause, UI plugin registry.
- Candidate list and order: `status.md`.
