# Changelog

All notable changes to Versatile Thermostat are recorded in this file. It is the single source of the release notes of the integration.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version numbers follow `MAJOR.MINOR.PATCH`. Versions are listed newest first. The published releases, their assets, the complete list of merged pull requests and the comparison links between versions are on the [GitHub releases page](https://github.com/jmcollin78/versatile_thermostat/releases/).

## [14.0.0] - 2027-01-02

> **Breaking changes & compatibility warnings**:
> - **Activity state semantics**: `device_actives` and `is_device_active` describe observed underlying activity, not eligibility to request the central boiler. Use `devices_calling_for_boiler` and `is_calling_for_boiler` for boiler demand. Update automations and dashboards that used activity state as a boiler-demand indicator. No stored configuration migration is required.
> - **Sleeping direct-valve thermostats**: reported-open valves remain observable during sleep but do not contribute to central boiler demand or electrical load-shedding gain. Sleeping direct-valve thermostats are not selected for load shedding.

- **Boiler demand and power**: central boiler decisions distinguish observed activity from boiler eligibility; power contributions and load-shedding calculations follow eligible underlying devices (#2418).
- **Direct-valve activity**: valve activity reflects reported opening independently of thermostat mode; boiler eligibility and HVAC action follow the associated climate and operating state (#2418).
- **Underlying climate actions**: `HVACAction.PREHEATING` is normalized to `HVACAction.HEATING`; defrosting remains observable activity without boiler eligibility, and distinct nonthermal actions aggregate safely to an unknown action (#2418).
- **Window-off delay after restart**: a previously detected open window keeps its state until the complete configured `window_off_delay` elapses after the sensor reports an available `off` state, and pending timers remain isolated from unrelated sensor changes (#2440, fixes #2439).
- **Valve recalibration**: incorrect-state repair is suspended during recalibration and resumes after state restoration; open valves remain observable without calling the central boiler (#2418).
- **Per-device setpoint diagnostics**: restore `underlying_temperature_tracking.underlyings[entity_id].last_sent_temperature` under `vtherm_over_climate` for automations that compare device setpoints (#2432, fixes #2378).
- **Reliable restart commands**: heat and cool modes sent during restart are carried by the next temperature command; delayed repair restores mode and setpoint sequentially, and redundant setpoint resends are suppressed when state already matches (#2325, fixes #2310 and #2336).
- **Central boiler decision plugins**: a plugin can decide whether to activate the central boiler or defer to configured thresholds; without a registered plugin the threshold-based decision remains unchanged (#2358, closes #2352). This requires `vtherm_api` 0.15.0 or later.
- **Central mode propagation**: selection changes publish immediately, notifications reach thermostats concurrently, reload reapplies the selected mode before the first calculation, and overlapping requests preserve the latest choice (#2417 and #2421, fixes #2398).
- **Preset after manual override**: selecting the previous preset again ends the manual override and reapplies that preset's temperature (#2425, fixes #2422).
- **YAML configuration on reload**: retain the global configuration when the last thermostat entry is reloaded, preserving expert regulation and other settings (#2407, fixes #2406).
- **Open-valve startup protection**: avoid closing open valves before the first central demand calculation (#2394, fixes #2343).
- **Central boiler climate tests**: stabilize central boiler state propagation across climate underlyings (#2436, fixes #2397).
- **Maintenance**: remove the unsupported PreCompact prompt hook (#2420, fixes #2419).

## [14.0.0-beta1] - 2026-12-30

> **Breaking changes & compatibility warnings**:
> - **Activity state semantics**: `device_actives` and `is_device_active` describe observed underlying activity, not eligibility to request the central boiler. Use `devices_calling_for_boiler` and `is_calling_for_boiler` for boiler demand. Update automations and dashboards that used activity state as a boiler-demand indicator. No stored configuration migration is required.
> - **Sleeping direct-valve thermostats**: reported-open valves remain observable during sleep but do not contribute to central boiler demand or electrical load-shedding gain. Sleeping direct-valve thermostats are not selected for load shedding.

- **Boiler demand and power**: central boiler counts and power contributions reflect eligible underlying devices rather than observed activity alone; the displayed mean cycle power remains unchanged (#2418).
- **Direct-valve activity**: valve activity reflects reported opening, independently of thermostat mode; boiler eligibility and estimated HVAC action consider the associated climate and operating state (#2418).
- **Underlying climate actions**: `HVACAction.PREHEATING` is normalized to `HVACAction.HEATING` and follows its activity and boiler-eligibility rules. `HVACAction.DEFROSTING` is reported as observed activity without boiler eligibility; distinct nonthermal actions among `FAN`, `DRYING`, and `DEFROSTING` yield an unknown aggregate action.
- **Valve recalibration**: incorrect-state repair is suspended during recalibration and resumes after state restoration; open valves remain observable without calling the central boiler (#2418).
- **Per-device setpoint diagnostics**: restore `underlying_temperature_tracking.underlyings[entity_id].last_sent_temperature` under `vtherm_over_climate` for automations that compare device setpoints (#2432, fixes #2378).

## [13.1.1] - 2026-12-29

- **Reliable restart commands for `over_climate` thermostats**: includes the restart, delayed repair and valve recalibration improvements from the 13.1.0 pre-release (#2325, fixes #2310 and #2336).
- **Central boiler decision plugins**: a plugin can decide whether to activate the central boiler or defer to its configured thresholds. Without a registered plugin, the threshold-based decision remains unchanged (#2358, closes #2352). This requires `vtherm_api` 0.15.0 or later.
- **YAML configuration on reload**: retain the global configuration when the last thermostat entry is reloaded, preserving expert regulation and other settings (#2407, fixes #2406).
- **Central mode propagation**: publish selection changes immediately, notify thermostats concurrently and apply the latest request when changes overlap (#2417, fixes #2398).
- **Central mode after reload**: apply the selected central mode to a thermostat before its first state calculation when the entry is reloaded (#2421).
- **Preset after manual override**: selecting the previous preset again ends the manual override and reapplies that preset's temperature (#2425, fixes #2422).
- **Power shedding and auto-start/stop**: includes the 13.0.2 fix for the interaction with `vtherm_auto_start_stop` (#2413, fixes #2412).

## [13.1.0] - 2026-12-26

- **Reliable restart commands for `over_climate` thermostats**: heat and cool modes sent during restart are carried by the next temperature command instead of racing with a separate HVAC mode command. A delayed 2-second check restores the mode and setpoint sequentially when needed, and a reported `off` state is repaired only when the incorrect-state repair option is enabled and is bounded to avoid repeated repairs (#2325, fixes #2310 and #2336).
- **Over `over_climate_valve` thermostats**: valve recalibration sends heat before the valve moves, and regulation sends an unchanged setpoint when a pending mode still needs to be applied (#2325).
- **Redundant setpoint suppression**: the 2-second repair skips a temperature resend when the underlying climate already reports the expected mode and setpoint, while missing or conflicting state is repaired normally (#2325, fixes #2336).
- **External hooks and bounded repairs**: mode, setpoint and recalibration commands remain observable by plugins, and incorrect-mode repair stops after the configured bounded attempts instead of flapping indefinitely (#2325).

## [13.0.2] - 2026-12-25

- **Power shedding and auto-start/stop interaction on `over_climate`**: fixed an infinite loop and premature shedding cancellation when power shedding (`overpowering`) is active alongside `vtherm_auto_start_stop`. Overpowering is cleared only when power returns within limits or when the requested mode becomes `off`/`sleep`, auto-start/stop is suspended while shedding is active, hidden presets (`power`, `safety`) do not reset the auto-start/stop switch delay, shed climate underlyings do not receive stale `set_temperature` commands while off and restart once shedding ends, and `update_states()` coalesces same-task re-entrant refreshes (#2413, fixes #2412).

## [13.0.1] - 2026-12-23

- **Orphaned follow-underlying switch cleanup**: obsolete core switch entries are removed from the entity registry during setup, while plugin-owned switches remain untouched (#2402, fixes #2396).

## [13.0.0] - 2026-12-21

> **Breaking changes & compatibility warnings**:
> - **Major breaking release**: the `auto_start_stop`, `heating_failure_detection`, and `auto_fan` features have been removed from the core integration and moved to external plugins. Existing core settings for these features are deleted and are not migrated to the plugins; legacy core entities and the `versatile_thermostat.set_auto_fan_mode` action are removed. Automations referencing removed entities or actions must be updated.
> - **`vtherm_dashboard` compatibility**: this release is designed to work with `vtherm_dashboard` v0.5.0. Earlier versions of `vtherm_dashboard` may be incompatible with VTherm 13.0.0.

- **Auto-fan is no longer part of the core**: auto-fan is provided by the [`vtherm_auto_fan_extended`](https://github.com/jmcollin78/vtherm_auto_fan_extended) plugin. The core configuration, automatic fan control and `versatile_thermostat.set_auto_fan_mode` action are removed. Install and configure the plugin separately: legacy settings are deleted and not transferred, and automations using the removed action require updating.
- **Heating failure detection is no longer part of the core**: heating failure detection is provided by the [`vtherm_heating_failure_detection`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection) plugin. The core feature, its configuration and sensor are removed. Configure the plugin separately: legacy settings are deleted and not transferred. The former core sensor is removed from the entity registry; its entity ID, including any custom name, may change.
- **Auto-start/stop is no longer part of the core**: the feature is entirely removed from the integration and is provided by the [`vtherm_auto_start_stop`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop) plugin, which becomes the only way to use it.
  - **Automatic migration of existing installations**: the configuration entry migration drops obsolete keys and removes the orphaned core entities. It runs once at startup and requires no action.
  - **Nothing changes for the consumers of the feature**: the plugin drives the thermostat through the same contract as the former core feature (`hvac_off_reason`, `hvac_mode_reason`, `versatile_thermostat_auto_start_stop_event`, `is_auto_start_stop_configured`, `auto_start_stop_manager`).
  - **Detection level**: the level saved by the core feature is not handed over. Set the level in the plugin, either globally or on the thermostat's dedicated configuration.
- **Timed preset restoration**: the preset requested while a timed preset is active is applied when the timer expires or is cancelled (#2388, fixes #2384).
- **Fractional central boiler thresholds**: central boiler power thresholds retain their decimal values (#2376, fixes #2375).
- **Fan and swing mode labels**: added state icons (#2382) and translated labels for fan and swing modes (#2381).
- **Configurable LLM tool exposure modes**: added configurable exposure modes for the LLM/MCP diagnostic tools.
- **Fan-only and dry mode temperature handling**: avoided sending temperature commands to underlying devices when operating in `fan_only` or `dry` mode.
- **Log collector restored after a reload**: reloading the only thermostat of an instance that has neither a central configuration nor a plugin drops the in-memory log buffer. The collector is re-attached when the entry is set up again, preserving buffered records across reloads.
- **Translations**: translated sensor names into the lagging languages.

## [13.0.0-beta1] - 2026-12-19

- **Timed preset restoration**: the preset requested while a timed preset is active is applied when the timer expires or is cancelled (#2388, fixes #2384).
- **Fractional central boiler thresholds**: central boiler power thresholds retain their decimal values (#2376, fixes #2375).
- **Fan and swing mode labels**: added state icons (#2382) and translated labels for fan and swing modes (#2381).

## [13.0.0-alpha1] - 2026-12-16

> **Breaking changes & compatibility warnings**:
> - **Major breaking release**: three core features (`auto_start_stop`, `heating_failure_detection`, and `auto_fan`) have been completely removed from the core integration and moved to external plugins. Existing core settings for these features are deleted and **not migrated** to the plugins; legacy core entities and the `versatile_thermostat.set_auto_fan_mode` action are removed. Automations referencing removed entities or actions must be updated.
> - **`vtherm_dashboard` compatibility**: this release is designed to work with **`vtherm_dashboard` v0.5.0** (not yet released at the time of `13.0.0-alpha1`). Earlier versions of `vtherm_dashboard` may be incompatible with VTherm 13.0.0.

- **Auto-fan is no longer part of the core**: auto-fan is provided by the [`vtherm_auto_fan_extended`](https://github.com/jmcollin78/vtherm_auto_fan_extended) plugin. The core configuration, automatic fan control and `versatile_thermostat.set_auto_fan_mode` action are removed. Install and configure the plugin separately: legacy settings are deleted and not transferred, and automations using the removed action require updating.
- **Heating failure detection is no longer part of the core**: heating failure detection is provided by the [`vtherm_heating_failure_detection`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection) plugin. The core feature, its configuration and sensor are removed. Configure the plugin separately: legacy settings are deleted and not transferred. The former core sensor is removed from the entity registry; its entity ID, including any custom name, may change.
- **Auto-start/stop is no longer part of the core**: the feature is entirely removed from the integration — the configuration step and its menu entry, the detection algorithm, the `switch` platform it required and the stop-mode selector entity. Auto-start/stop is provided by the [`vtherm_auto_start_stop`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop) plugin, which becomes the only way to use it. Install it, then create its configuration: it covers the thermostats you select and publishes its own controls on each of them.
  - **Automatic migration of existing installations**: the configuration entry migration (`2.5` → `2.6`) drops the obsolete keys (`use_auto_start_stop_feature`, `auto_start_stop_level`, `auto_start_stop_migrated_by`, `auto_start_stop_entity_ids`) and removes the orphaned core entities (`Enable auto start/stop` switch and `Auto start/stop stop mode` selector) from the entity registry. It runs once at startup and requires no action.
  - **Nothing changes for the consumers of the feature**: the plugin drives the thermostat through the same contract as the former core feature (`hvac_off_reason`, `hvac_mode_reason`, `versatile_thermostat_auto_start_stop_event`, `is_auto_start_stop_configured`, `auto_start_stop_manager`).
  - **Detection level**: the level saved by the core feature is not handed over. Set the level in the plugin, either globally or on the thermostat's dedicated configuration.
- **Configurable LLM tool exposure modes**: added configurable exposure modes for the LLM/MCP diagnostic tools.
- **Fan-only and dry mode temperature handling**: avoided sending temperature commands to underlying devices when operating in `fan_only` or `dry` mode.
- **Log collector restored after a reload**: reloading the only thermostat of an instance that has neither a central configuration nor a plugin dropped the in-memory log buffer, so `versatile_thermostat.download_logs` did nothing and the log LLM tool reported the collector as unavailable until Home Assistant was restarted. The collector feeding the VTherm loggers is re-attached when the entry is set up again: the buffered records survive the reload and both consumers keep working. When the collector is genuinely unavailable, the action now fails with an explicit error instead of appearing to succeed.
- **Timed preset restoration (#2384)**: timed presets apply the desired preset in force at expiry or cancellation instead of restoring a snapshot from before the timer. Automations that rely on the pre-timer preset returning must select that preset explicitly.
- **Translations**: translated sensor names into the lagging languages.

## [12.1.1] - 2026-12-14

- **Device info `model` regression fix**: the `model` of a device info is read through a single helper that accepts every shape Home Assistant provides — `DeviceInfo`, `ChildDeviceInfo` or a plain mapping — so the VTherm selection loops skip foreign climate entities instead of raising. Central preset initialisation, central mode notification, central power shedding and the auto-start/stop migration no longer fail when an unrelated climate entity publishes a plain mapping or a `ChildDeviceInfo`.

## [12.1.0] - 2026-12-13

- **Home Assistant 2026.11 / 2026.12 deprecation migration**: `ClimateEntity` temperature properties are migrated to `native_*` (`native_temperature_unit`, `native_current_temperature`, `native_target_temperature`, `native_target_temperature_high`, `native_target_temperature_low`) while keeping the public plugin contract intact.
- **In-place entity renaming**: VTherm entities implement `async_entity_id_changed` so Home Assistant renames them in place instead of removing and re-adding them; companion entities and central boiler listeners follow the renamed entity IDs automatically.
- **Regulation and central boiler fixes**:
  - **Auto TPI**: evaluates the central boiler over the ON phase of the cycle.
  - **Central boiler**: cancels a pending activation when heating demand drops.
  - **`over_climate`**: keeps regulation calculated while auto-stopped when requested by the auto-start/stop owner.
  - **`over_climate_valve`**: does not resend a setpoint the TRV has already received.
  - **`over_valve`**: forces valve recalculation when `hvac_mode` changes.
  - **Temperature step**: configuration forms refuse a non-positive temperature step, and existing stored configurations with a zero step are clamped to the default.

## [12.0.0] - 2026-12-07

- **Underlying tracking leaves the core**: the `Follow underlying temp change` switch of `over_climate` thermostats and the tracking logic it drove are removed. The feature is provided by the [`vtherm_follow_device_changes`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes) plugin, which adds a switch to each `over_climate` thermostat with dedicated plugin settings or covered by the plugin's global settings. Global settings provide defaults; they do not have a master switch.
- **Existing automations keep working**: the plugin takes over the entity identifier of the switch previously published by the core, so the automations and scripts that use it need no change.

## [11.0.0] - 2026-12-02

- **Auto TPI rewritten** (see [Auto TPI](documentation/en/feature-autotpi.md)):
  - Kint is learned over temperature rise windows sized from the rise speed, toward a target speed set by the heater **heating time**. Noisy sensors or sensors with a 0.1 °C step no longer drive Kint down.
  - Kext is learned once the room has settled near the setpoint, with a weighted average. Continuous Kext keeps a fixed smoothing and is used by the regulation right away.
  - The configuration keeps only the heating time and continuous Kext. The heating capacity, the bootstrap, the learning type, the advanced settings, the aggressiveness and the cooling time are removed.
  - Removed: the `auto_tpi_calibrate_capacity` action and the `allow_kint_boost_on_stagnation` / `allow_kext_compensation_on_overshoot` fields of `set_auto_tpi_mode`. Update the automations that use them.
  - Coefficients learned before may be wrong (Kint often far too low): a repair asks to start a new learning session.
- **TPI thresholds**: the high and low thresholds work as a hysteresis on the temperature only and no longer depend on the temperature slope.
- **Deprecated features in the configuration**: auto-start/stop and heating failure detection are deprecated and replaced by the [`vtherm_auto_start_stop`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop) and [`vtherm_heating_failure_detection`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection) plugins. Their configuration forms and menu entries say so and link to the plugin catalog. The core configuration keeps working, unchanged. The `Follow underlying temp change` switch of `over_climate` thermostats is now provided by the [`vtherm_follow_device_changes`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes) plugin.

## [10.6.5] - 2026-11-12

- **Central configuration in the LLM/MCP diagnostics** (see [LLM/MCP integration](documentation/en/feature-llm-mcp.md)): the readings exposed to the assistant include the central configuration and, for each _VTherm_, its inheritance groups; the diagnostics distinguish the central settings, the effective values, the central mode and the boiler.

## [10.6.4] - 2026-11-08

- **More diagnostic tools for the LLM/MCP integration** (see [LLM/MCP integration](documentation/en/feature-llm-mcp.md)): the assistant can diagnose a thermostat and read the Recorder history in read-only mode, and the TPI coefficients can be analysed from the history.

## [9.3.0] - 2026-03-22

- **Stuck valve detection**: the heating failure detection now diagnoses whether an anomaly on an `over_climate_valve` VTherm is caused by a stuck TRV valve (stuck open or closed) by comparing the commanded state with the real state. This information - `root_cause` - is sent in the anomaly event, allowing you to take appropriate actions (notification, valve recovery, etc.). More information [here](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection).
- **Auto-relock after unlock**: added the `auto_relock_sec` parameter to the lock feature. When configured, the thermostat automatically re-locks after the specified number of seconds following an unlock. The feature is disabled by setting it to 0; the default is 30 seconds. More information [here](documentation/en/feature-lock.md).
- **Command resend**: new feature that automatically detects and corrects discrepancies between the state desired by the thermostat and the actual state of the underlying devices. A command that is not properly applied to the device is resent, which improves reliability in unstable environments or with unreliable equipment. More information [here](documentation/en/feature-advanced.md).
- **Timed preset restoration after restart**: the configured timed preset is restored after a thermostat or Home Assistant restart, and keeps working normally. More information [here](documentation/en/feature-timed-preset.md).
- **Increased power control precision**: the boiler activation threshold (`power_activation_threshold`) accepts decimal values (0.1, 0.5, etc.) for a finer control of the activation power. More information [here](documentation/en/feature-power.md).
- **Sensor availability improvements**: better support for determining temperature sensor availability using Home Assistant `last_updated` metadata, improving detection of signal loss.
- **Underlying hooks for plugins**: plugin feature managers can follow the commands sent to the underlying devices (HVAC mode change, valve commands, power requested and applied by the cycle scheduler) through the optional hooks of `vtherm_api` 0.9.0. Nothing to configure in VTherm. More information [here](https://github.com/jmcollin78/versatile_thermostat/issues/2181).
- **Plugins can change some commands**: with `vtherm_api` 0.10.0, plugin feature managers can change the opening degree written to a valve (or write the valve themselves) and adjust the calibration offset. Nothing to configure in VTherm.

## [9.2.0] - 2026-03-15

- **New cycle scheduler**: a new way of managing the heating/off cycles of `over_switch` VTherms. The previous algorithm had a time drift and its first cycles were not optimal, which disrupted the TPI and especially the Auto TPI. The new `Cycle Scheduler` solves these issues. The change is completely transparent.
- **Log collector**: it collects the logs in the background at the finest level, and an action (formerly a service) extracts them into a file that you attach to your support request. Your support requests often fail because logs are missing, over the wrong period, or not targeted at the faulty thermostat at the right log level; this is especially true for hard-to-reproduce bugs. The log analyzer of the website launched in 9.1 digests these logs. More information [here](documentation/en/feature-logs-collector.md).
- **Stabilization of 9.x**: major version 9 brought many changes that generated some anomalies. This version provides the latest fixes related to version 9.

## [9.1.0] - 2026-03-07

- **New logo**: inspired by the work of @Krzysztonek (see [here](https://github.com/jmcollin78/versatile_thermostat/pull/1598)), VTherm benefits from the feature introduced in [HA 2026.03](https://developers.home-assistant.io/blog/2026/02/24/brands-proxy-api/) to change its logo.
- **A website**: created by @bontiv, it addresses one of the major challenges of VTherm, documentation, and lets you analyze your logs. Provide the logs (in debug mode) and zoom in on a thermostat, focus on a time period, filter what interests you. Discover it here: [Versatile Thermostat website](https://www.versatile-thermostat.org/).
- **Official release of the Auto TPI feature**: it calculates the optimal coefficient values for the [TPI](documentation/en/algorithms.md#the-tpi-algorithm). Do not skip the documentation if you plan to use it.
- **Reliance on the state of the underlying devices**: VTherm now relies on the state reported by the underlying devices in Home Assistant. As long as all underlying devices do not have a known state, the VTherm remains disabled.

## [8.6.0] - 2026-01-17

- Added the `max_opening_degrees` parameter for `over_climate_valve` VTherms, which limits the maximum opening percentage of each valve to control the hot water flow and optimize the energy consumption or other use cases.
- Added a valve recalibration function for an _VTherm_ `over_climate_valve`, which forces a maximum opening then a maximum closing to attempt a recalibration of a TRV. More information [here](documentation/en/feature-recalibrate-valves.md).

## [8.5.0] - 2026-01-05

- Added the heating failure detection for VTherms using the TPI algorithm. It detects two types of anomalies:
  - **heating failure**: the radiator heats strongly (high `on_percent`) but the temperature does not increase,
  - **cooling failure**: the radiator does not heat (`on_percent` at 0) but the temperature keeps rising.

  These anomalies may indicate an open window, a faulty radiator or an external heat source. The feature sends events that can be used to trigger automations (notifications, alerts, etc.). More information [here](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection).

## [8.4.0] - 2025-12-30

- Added the Auto TPI (experimental). This new feature calculates the best coefficients for the TPI algorithm. More information [here](documentation/en/feature-autotpi.md).
- Added a temperature synchronization function for a device controlled in `over_climate` mode. Depending on the capabilities of the device, _VTherm_ controls an offset calibration entity or directly an external temperature entity. More information [here](documentation/en/feature-sync_device_temp.md).
- Added a feature named "timed preset", which selects a preset for a certain duration and comes back to the previous preset once the delay expires. It is fully described [here](documentation/en/feature-timed-preset.md).

## [8.3.0] - 2025-12-13

- Added a configurable delay before activating the central boiler.
- Added a trigger for the central boiler when the total activated power exceeds a threshold. To make this feature work:
  - Configure the power threshold that triggers the boiler. This is a new entity available in the `central configuration` device.
  - Configure the power values of the VTherms. This can be found on the first configuration page of each VTherm.
  - Check the `Used by central boiler` box.

  Each time a VTherm is activated, its configured power is added to the total and, if the threshold is exceeded, the central boiler is activated after the delay.

  The previous counter for the number of activated devices and its threshold still exist. To disable one of the thresholds (the power threshold or the activated-devices count threshold), set it to zero. As soon as either of the two non-zero thresholds is exceeded, the boiler is activated: a logical "or" is applied between the two thresholds.

  More information [here](documentation/en/feature-central-boiler.md).

## [8.2.0] - 2025-12-02

- Added a feature to lock / unlock a VTherm with an optional code. More information [here](documentation/en/feature-lock.md).

## [8.1.0] - 2025-11-23

- For `over_climate` with regulation by direct valve control, two new parameters are added to the existing `minimum_opening_degrees`:
  - `opening_threshold`: the valve opening value under which the valve is considered as closed (and then `max_closing_degree` applies),
  - `max_closing_degree`: the maximum closing degree value. The valve is never closed above this value. Set it to 100 to fully close the valve when no heating is needed,
  - `minimum_opening_degrees`: the minimum opening degree value for each underlying device when `opening_threshold` is exceeded, comma separated. Default to 0. Example: 20, 25, 30. When the heating starts, the valve starts opening with this value and continuously increases as long as more heating is needed.

  ![Opening degree graph](images/opening-degree-graph.png)

  More information can be found in the discussion thread about this here: https://github.com/jmcollin78/versatile_thermostat/issues/1220

## [8.0.0] - 2025-11-19

This is a major release. It rewrites a significant part of the internal mechanisms of Versatile Thermostat by introducing several new features:

1. _requested state / current state_: VTherm now has 2 states. The requested state is the state requested by the user (or Scheduler). The current state is the state currently applied to the VTherm. The latter depends on the different VTherm functions. For example, the user can request (requested state) to have heating on with Comfort preset but since the window has been detected open, the VTherm is actually off. This dual management always preserves the request of the user and applies the result of the different functions on this user request to get the current state. This better handles cases where multiple functions want to act on the VTherm state (window opening and power shedding for example). It also ensures a return to the initial request of the user when no detection is in progress anymore.
2. _time filtering_: the time filtering operation has been revised. Time filtering prevents sending too many commands to a controlled equipment to avoid consuming too much battery (battery-powered TRV for example), changing setpoints too frequently (heat pump, pellet stove, underfloor heating, ...). The new operation is as follows: explicit user (or Scheduler) requests are always immediately taken into account and are not filtered. Only changes related to external conditions (room temperature for example) are potentially filtered. Filtering consists of resending the desired command later and not ignoring the command as was previously the case. The `auto_regulation_dtemp` parameter allows adjusting the delay.
3. _hvac_action improvement_: the `hvac_action` reflects the current activation state of the controlled equipment. For an `over_switch` type it reflects the switch activation state, for an `over_valve` or valve regulation it is active when the valve opening is greater than the minimum valve opening (or 0 if not configured), for an `over_climate` it reflects the `hvac_action` of the underlying `climate` if available or a simulation otherwise.
4. _custom attributes_: the organization of the custom attributes accessible in Developer Tools / States has been reorganized into sections depending on the VTherm type and each activated function. More information [here](documentation/en/reference.md#custom-attributes).
5. _power shedding_: the power shedding algorithm now takes into account the equipment shutdown between two measurements of home power consumption. Suppose you have power consumption feedback every 5 minutes: if a radiator is turned off between 2 measurements, then turning on a new one may be authorized. Before, only turn-ons were taken into account between 2 measurements. As before, the next power consumption feedback possibly sheds more or less.
6. _auto-start/stop_: auto-start/stop is only useful for `over_climate` type VTherm without direct valve control. The option has been removed for other VTherm types.
7. _VTherm UI Card_: all these modifications allowed a major evolution of the [VTherm UI Card](documentation/en/additions.md#the-versatile-thermostat-ui-card) to integrate messages explaining the current state (why does my VTherm have this target temperature?) and if time filtering is in progress - so the underlying state update has been delayed.
8. _log improvements_: logs have been improved to simplify debugging. Logs in the form `--------------------> NEW EVENT: VersatileThermostat-Inversed ...` inform of an event impacting the VTherm state.

### ⚠️ Breaking changes

This major release includes breaking changes from the previous version:

- `versatile_thermostat_security_event` has been renamed to `versatile_thermostat_safety_event`. The automations that use this event must be updated.
- Custom attributes have been reorganized. The automations or Jinja templates that use them must be updated.
- The [VTherm UI Card](documentation/en/additions.md#the-versatile-thermostat-ui-card) must be updated to at least V2.0 to be compatible.

Despite the automated test suite of the integration and the care taken with this major release, the installation may disrupt the states of the VTherms. Check the preset, the `hvac_mode` and possibly the setpoint temperature of each VTherm after the installation.

## [7.4.0] - 2025-10-11

- Added thresholds to enable or disable the TPI algorithm when the temperature exceeds the setpoint. This prevents the heater from turning on/off for short periods, which is ideal for wood stoves that take a long time to heat up. See [TPI](documentation/en/algorithms.md#the-tpi-algorithm).
- Added a sleep mode for VTherms of type `over_climate` with regulation by direct valve control. This mode sets the thermostat to off mode but with the valve 100% open. It is useful for long periods without heating if the boiler circulates water from time to time. The [VTherm UI Card](documentation/en/additions.md#the-versatile-thermostat-ui-card) must be updated to view this new mode.

## [7.2.0] - 2025-02-04

- Native support for devices controlled via a `select` (or `input_select`) or `climate` entity for _VTherm_ of type `over_switch`. This update makes the creation of virtual switches obsolete for integrating Nodon, Heaty, eCosy, etc. More information [here](documentation/en/over-switch.md#command-customization).
- Documentation links: experimental links to the documentation from the configuration pages. The link is accessible via the icon [![?](https://img.icons8.com/color/18/help.png)](documentation/en/over-switch.md#configuration). This feature is currently tested on some configuration pages.

## [7.1.0] - 2025-01-05

- Redesign of the load-shedding function (power management). Load-shedding is now handled centrally (previously, each _VTherm_ was autonomous). This allows for a much more efficient management and a prioritization of the load-shedding on the devices that are close to the setpoint. A centralized configuration with power management enabled is required. More information [here](documentation/en/feature-power.md).

## [6.8.0] - 2024-12-07

- Added a new regulation method for `over_climate` type Versatile Thermostats. This method, called "Direct Valve Control", allows a direct control of a TRV valve and possibly an offset to calibrate the internal thermometer of the TRV. It has been tested with Sonoff TRVZB and extended to other TRV types where the valve can be directly controlled via `number` entities. More information [here](documentation/en/over-climate.md#self-regulation) and [here](documentation/en/self-regulation.md#self-regulation-by-direct-valve-control).

## [6.5.0] - 2024-11-01

- Added a new feature for the automatic stop and restart of a `VTherm over_climate` [#585](https://github.com/jmcollin78/versatile_thermostat/issues/585).
- Improved handling of openings on startup: the state of an opening is memorized and recalculated on a Home Assistant restart [#504](https://github.com/jmcollin78/versatile_thermostat/issues/504).

## [6.0.0] - 2024-03-16

- Added `number` domain entities to configure the preset temperatures [354](https://github.com/jmcollin78/versatile_thermostat/issues/354).
- Complete redesign of the configuration menu to remove temperatures and use a menu instead of a configuration tunnel [354](https://github.com/jmcollin78/versatile_thermostat/issues/354).

## [5.4.1] - 2024-02-04

- Added the temperature step [#311](https://github.com/jmcollin78/versatile_thermostat/issues/311).
- Added regulation thresholds for `over_valve` to prevent an excessive battery drain of the TRVs [#338](https://github.com/jmcollin78/versatile_thermostat/issues/338).
- Added an option to use the internal temperature of a TRV to force the auto-regulation [#348](https://github.com/jmcollin78/versatile_thermostat/issues/348).
- Added a keep-alive function for `over_switch` VTherms [#345](https://github.com/jmcollin78/versatile_thermostat/issues/345).

## [5.3.3] - 2024-01-20

- Added a function to control a central boiler [#234](https://github.com/jmcollin78/versatile_thermostat/issues/234). More information [here](documentation/en/feature-central-boiler.md).
- Added the ability to disable the security mode for the external thermometer [#343](https://github.com/jmcollin78/versatile_thermostat/issues/343).

## [5.2.0] - 2024-01-03

- Added a `central_mode` to control all VTherms centrally [#158](https://github.com/jmcollin78/versatile_thermostat/issues/158).

## [5.1.0] - 2023-12-20

- Limitation of the values sent to the valves and to the underlying climate temperature.

## [5.0.0] - 2023-12-17

- Added the central configuration to combine configurable attributes [#239](https://github.com/jmcollin78/versatile_thermostat/issues/239).

## [4.3.0] - 2023-12-10

- Added an auto-fan mode for `over_climate` type to activate the ventilation if the temperature difference is large [#223](https://github.com/jmcollin78/versatile_thermostat/issues/223).

## [4.2.0] - 2023-12-03

- The temperature curve slope is now calculated in °/hour instead of °/min [#242](https://github.com/jmcollin78/versatile_thermostat/issues/242).
- Fixed the automatic opening detection by adding a temperature curve smoothing.

## [4.1.0] - 2023-11-17

- Added an **Expert** regulation mode where users specify their own auto-regulation parameters instead of using pre-programmed ones [#194](https://github.com/jmcollin78/versatile_thermostat/issues/194).

## [4.0.0] - 2023-11-06

- Added support for the **Versatile Thermostat UI Card**. See [Versatile Thermostat UI Card](https://github.com/jmcollin78/versatile-thermostat-ui-card).
- Added a **Slow** regulation mode for slow-latency heating devices [#168](https://github.com/jmcollin78/versatile_thermostat/issues/168).
- Changed how the **power is calculated** for VTherms with multi-underlying equipment [#146](https://github.com/jmcollin78/versatile_thermostat/issues/146).
- Added support for AC and Heat for VTherms via a switch [#144](https://github.com/jmcollin78/versatile_thermostat/pull/144).

## [3.8.0] - 2023-11-01

- Added an **auto-regulation** function for `over_climate` thermostats regulated by the underlying climate. See [Auto-regulation](documentation/en/over-climate.md#self-regulation) and [#129](https://github.com/jmcollin78/versatile_thermostat/issues/129).
- Added the **ability to invert the control** for `over_switch` thermostats to address the installations with pilot wire and diode [#124](https://github.com/jmcollin78/versatile_thermostat/issues/124).

## [3.7.0] - 2023-10-30

- Added the `over_valve` Versatile Thermostat type to control a TRV valve directly or any other dimmer type equipment for heating. The regulation is done directly by adjusting the opening percentage of the underlying entity: 0 means the valve is off, 100 means the valve is fully open. See [#131](https://github.com/jmcollin78/versatile_thermostat/issues/131).
- Added a bypass function for the opening detection [#138](https://github.com/jmcollin78/versatile_thermostat/issues/138).
- Added the Slovak language support.

## [3.6.0] - 2023-10-21

- Added the `motion_off_delay` parameter to improve the motion detection handling [#116](https://github.com/jmcollin78/versatile_thermostat/issues/116), [#128](https://github.com/jmcollin78/versatile_thermostat/issues/128).
- Added the AC mode (air conditioning) for `over_switch` VTherm.
- Prepared the GitHub project to facilitate the contributions [#127](https://github.com/jmcollin78/versatile_thermostat/issues/127).

## [3.5.0] - 2023-10-07

- Multiple thermostats possible in "thermostat over climate" mode [#113](https://github.com/jmcollin78/versatile_thermostat/issues/113).

## [3.4.0] - 2023-10-07

- Bug fix and exposure of the preset temperatures for the AC mode [#103](https://github.com/jmcollin78/versatile_thermostat/issues/103).

## [3.3.0] - 2023-07-22

- Added the Air Conditioning (AC) mode. This function allows the use of the AC mode of the underlying thermostat. To use it, check the "Use AC Mode" option and define temperature values for the presets and the away presets.

## [3.2.0] - 2023-03-19

- Added the ability to control multiple switches from the same thermostat. In this mode, the switches are triggered with a delay to minimize the power required at any given time (minimizing overlap periods). See [Configuration](documentation/en/over-switch.md#the-underlying-devices).

## [3.1.0] - 2023-03-12

- Added the window/door open detection by temperature drop. This feature automatically stops a radiator when the temperature drops suddenly. See [Auto Mode](documentation/en/feature-window.md#auto-mode).

## [3.0.0] - 2023-03-05

- Added the thermostat equipment and its associated sensors (binary and non-binary). Much closer to the Home Assistant philosophy, the energy consumed by the radiator controlled by the thermostat and many other sensors useful for the automations and dashboards are directly accessible.

## [2.3.0] - 2023-02-26

- Added the measurement of the power and of the energy for the radiator controlled by the thermostat.

## [2.2.0] - 2023-02-11

- Added a safety function to prevent leaving a radiator heating indefinitely in case of thermometer failure.

## [2.0.0] - 2023-02-03

- Added the "over climate" thermostat, allowing any thermostat to be transformed into a Versatile Thermostat and to gain all its functionalities.

<!-- Version links -->
[13.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/12.1.1...13.0.0
[12.1.1]: https://github.com/jmcollin78/versatile_thermostat/compare/12.1.0...12.1.1
[12.1.0]: https://github.com/jmcollin78/versatile_thermostat/compare/12.0.0...12.1.0
[12.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/11.0.0...12.0.0
[11.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/10.6.5...11.0.0
[10.6.5]: https://github.com/jmcollin78/versatile_thermostat/compare/10.6.4...10.6.5
[10.6.4]: https://github.com/jmcollin78/versatile_thermostat/compare/9.3.0...10.6.4
[9.3.0]: https://github.com/jmcollin78/versatile_thermostat/compare/9.2.0...9.3.0
[9.2.0]: https://github.com/jmcollin78/versatile_thermostat/compare/9.1.0...9.2.0
[9.1.0]: https://github.com/jmcollin78/versatile_thermostat/compare/8.6.0...9.1.0
[8.6.0]: https://github.com/jmcollin78/versatile_thermostat/compare/8.5.0...8.6.0
[8.5.0]: https://github.com/jmcollin78/versatile_thermostat/compare/8.4.0...8.5.0
[8.4.0]: https://github.com/jmcollin78/versatile_thermostat/compare/8.3.0...8.4.0
[8.3.0]: https://github.com/jmcollin78/versatile_thermostat/compare/8.2.0...8.3.0
[8.2.0]: https://github.com/jmcollin78/versatile_thermostat/compare/8.1.0...8.2.0
[8.1.0]: https://github.com/jmcollin78/versatile_thermostat/compare/8.0.0...8.1.0
[8.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/7.4.0...8.0.0
[7.4.0]: https://github.com/jmcollin78/versatile_thermostat/compare/7.2.0...7.4.0
[7.2.0]: https://github.com/jmcollin78/versatile_thermostat/compare/7.1.0...7.2.0
[7.1.0]: https://github.com/jmcollin78/versatile_thermostat/compare/6.8.0...7.1.0
[6.8.0]: https://github.com/jmcollin78/versatile_thermostat/compare/6.5.0...6.8.0
[6.5.0]: https://github.com/jmcollin78/versatile_thermostat/compare/6.0.0...6.5.0
[6.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/5.4.1...6.0.0
[5.4.1]: https://github.com/jmcollin78/versatile_thermostat/compare/5.3.3...5.4.1
[5.3.3]: https://github.com/jmcollin78/versatile_thermostat/compare/5.2.0...5.3.3
[5.2.0]: https://github.com/jmcollin78/versatile_thermostat/compare/5.1.0...5.2.0
[5.1.0]: https://github.com/jmcollin78/versatile_thermostat/compare/5.0.0...5.1.0
[5.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/4.3.0...5.0.0
[4.3.0]: https://github.com/jmcollin78/versatile_thermostat/compare/4.2.0...4.3.0
[4.2.0]: https://github.com/jmcollin78/versatile_thermostat/compare/4.1.0...4.2.0
[4.1.0]: https://github.com/jmcollin78/versatile_thermostat/compare/4.0.0...4.1.0
[4.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.8.0...4.0.0
[3.8.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.7.0...3.8.0
[3.7.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.6.0...3.7.0
[3.6.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.5.0...3.6.0
[3.5.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.4.0...3.5.0
[3.4.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.3.0...3.4.0
[3.3.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.2.0...3.3.0
[3.2.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.1.0...3.2.0
[3.1.0]: https://github.com/jmcollin78/versatile_thermostat/compare/3.0.0...3.1.0
[3.0.0]: https://github.com/jmcollin78/versatile_thermostat/compare/2.3.0...3.0.0
[2.3.0]: https://github.com/jmcollin78/versatile_thermostat/compare/2.2.0...2.3.0
[2.2.0]: https://github.com/jmcollin78/versatile_thermostat/compare/2.0.0...2.2.0
[2.0.0]: https://github.com/jmcollin78/versatile_thermostat/releases/tag/2.0.0
