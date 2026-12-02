# External Demand Runtime

The optional contracts in `vtherm_api` let a feature-manager plugin observe
underlying climates and submit a mode or target temperature to the thermostat.
The thermostat owns admission, requested and effective state, protections,
preset behavior and device command dispatch. The plugin owns its interpretation
of observations, debounce, echo detection and any command budget.

The minimum API dependency is `vtherm_api>=0.14.1`. Existing feature managers do
not have to implement these optional protocols.

## Runtime Facts

`InterfaceVariationRuntime` exposes `requested_target_temperature`,
`requested_preset` and `intention_revision`, in addition to the base runtime's
requested HVAC mode. Each actual requested-state field change advances the
revision; forcing a recalculation does not. Revisions are process-local and are
not restored from Home Assistant.

`InterfaceUnderlyingDiagnosticsRuntime.underlying_diagnostics` returns immutable
copies of climate observations, commanded mode, availability and send
references. A thermostat without underlying climates returns an empty tuple.
No underlying object crosses the plugin boundary.

## Observations

A configured manager can implement
`async_on_underlying_observed(UnderlyingObservation)`. Each changed attribute
produces an observation after the observation cache and normal handling have
been updated. Initial cached states do not count as device gestures. During
valve recalibration, usable device changes are withheld; disappearance and
unavailability can still invalidate plugin state.

An observation includes delivered old and new values, filtered mode and target,
device step with thermostat fallback, bounds, the last sent or acknowledged
target, last OFF timestamp, initialization state, intention revision and a
monotonic timestamp. An out-of-range or nonnumeric target remains observable,
with `observed_target_temperature=None`. A removed entity produces `REMOVED`;
availability transitions produce `AVAILABILITY`.

## External Demands

`InterfaceExternalDemandRuntime.async_request_external_demand` accepts an
immutable `ExternalDemand` and returns an `ExternalDemandResult`.

- `origin` is a nonempty plugin-owned string, not a feature name interpreted by
  the core. It becomes the cause of the induced commands.
- The requested mode must be offered by the thermostat. A supplied target must
  be finite and within thermostat bounds.
- Plugin demands are classified as **automations** for the source-specific lock,
  independently of the most recent Home Assistant user context.
- A thermostat that is not ready returns `NOT_READY`; an exclusive valve
  recalibration returns `REFUSED`. A mismatched `expected_revision` returns
  `STALE`. Rejected admission leaves the request unchanged.
- Manual-gesture targets use the configured manual override and its return
  preset. Without an override, the requested preset becomes `none` and an
  active timed preset is cancelled without restoring its old request.
- A target-only demand preserves requested OFF. All accepted requests still
  pass through the normal effective-state protections.
- `echo_of_device_state` acknowledges matching observed device targets in the
  core's send reference. Plugins never write the send cache themselves.
- `APPLIED` means requested values changed, including the preset; `UNCHANGED`
  means they did not. Device service failure is separate from adoption and is
  described by command reports.
- A core application exception returns `REFUSED` and restores the previous
  requested, effective and timed-preset state when no newer intention has
  superseded the demand. Already dispatched physical commands cannot be
  transactionally undone.

## Command Notifications And Reports

`async_on_external_command(ExternalCommandInfo)` notifies configured managers
before accepted public commands are applied. It distinguishes user commands
from internal operations such as recalibration, timed expiration and automatic
fan adjustment. Plugin demands carry their origin; commands made directly on
the thermostat have no plugin origin.

`async_on_underlying_command_sent(UnderlyingCommandReport)` reports an induced
climate attempt and its outcome: `SENT`, `ALREADY_IN_PLACE`, `BLOCKED`, `SHED` or
`FAILED`. An ordinary command without an origin produces no report. `SENT`
means the Home Assistant service call returned, not that physical device
feedback confirmed actuation.

Commands derived from one demand share an opaque `demand_id`. Explicitly
deferred commands retain that ID and have `is_deferred=True`. Operation scopes
belong to one thermostat and one task; unrelated tasks and periodic cycles do
not inherit an induced-command budget.

Reports are after-decision notifications, not a pre-send admission mechanism.
A plugin accounting for a budget from these reports can exceed that budget
through commands already admitted or deferred. It must not interpret a report
as a veto opportunity.

All optional async hooks use the configured-manager dispatch and timeout/error
isolation. A failing plugin does not prevent normal core handling or a command.

## Timed-Preset Expiration Holds

`InterfacePresetExpirationHold` exposes asynchronous hold and release methods.
A hold returns an opaque token and suspends expiration processing without
changing the expiration date. Durations must be finite and positive; the core
caps each request at 30 seconds. Multiple holds, including repeated origins,
are independent. Releasing an unknown or already released token is harmless.

The last release processes an overdue expiration or rearms its original date.
Real requested-state changes invalidate generic holds. Unload cancels their
timers. A hold acquired from the expiration notification cannot restart that
expiration's waiting period. The legacy internal pause mechanism remains
independent while its consumer exists.

## Core Ownership

| Module                            | Responsibility                                                          |
| --------------------------------- | ----------------------------------------------------------------------- |
| `external_manager.py`             | Optional configured-manager hook dispatch                               |
| `external_demand.py`              | Admission, command notification, manual demand application and recovery |
| `operation_context.py`            | Task-local correlation and explicit deferred restoration                |
| `underlying_facts.py`             | Immutable diagnostics and observation construction                      |
| `underlying_command.py`           | Common service outcomes and induced-command reports                     |
| `feature_timed_preset_manager.py` | Preset semantics, expiration holds and timer cleanup                    |

Contract integration tests live in `tests/test_external_runtime_contracts.py`;
hold tests also exercise the timed-preset manager directly. The built-in
device-following feature and its restored switch remain separate consumers
until their identity and state migration are defined.