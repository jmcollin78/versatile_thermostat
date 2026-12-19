# Design

## Context

See `proposal.md` - Why for the motivation (#2384) and `specs/timed-presets/spec.md` for the
requirements. This section only records the current state and the constraints that shape the
approach.

Three facts about the code on `main` at `c888b7e` drive every decision below.

1. The timed preset is written into the desired preset. `FeatureTimedPresetManager._activate_timed_preset`
   calls `vtherm.requested_state.set_preset(preset)` (`feature_timed_preset_manager.py` L247-249, added by
   commit `653fa106` for #1933), and `restore_state` repeats the same write after a restart
   (L130-132). `requested_state.preset` is therefore the timed preset for the whole duration, and
   whatever the user selects with `climate.set_preset_mode` is one more write of the same field,
   indistinguishable from the forced value and overwritten at the end by the snapshot restored at
   L449-451.
2. `StateManager.calculate_current_preset` only consults the timed preset when the effective HVAC
   mode is not `off` (`state_manager.py` L241: `elif vtherm.timed_preset_manager.is_timed_preset_active and self._current_state.hvac_mode != VThermHvacMode_OFF`).
   Under `off`, the `else` branch propagates `requested_state.preset`. Verified by execution: with
   `over_switch`, HVAC `off`, desired `eco`, then `set_timed_preset("comfort", 30)`, the effective
   preset is `comfort` and the target temperature `19.0` **because** the write put `comfort` into
   `requested_state.preset`, not because of the `elif` branch. The brief's assumption that
   `current_state.preset` is `none` under `off` is inexact: under `off` today the effective preset
   simply mirrors the requested preset. Removing the write alone therefore re-exposes #1933.
3. `_original_preset` has two roles. `set_timed_preset` (L186-188) records it as the restoration
   target of the timed preset, and `start_manual_override` (L227-228) records it as the revert
   target of the manual override (issue #1875 / PR #2106). Only the first role is the cause of
   #2384; the second is a shipped feature asserted by `tests/test_manual_override.py`.

Constraints from the project: lean core (`base_thermostat.py` is ~2740 lines and must not grow; a
single well-named hook would be acceptable but is not needed here, see D4); plugin-first with no
`vtherm_api` contract change (verified: the API exposes `InterfacePresetExpirationHold`, the
`TIMED_PRESET_EVENT` constant and `InterfaceVariationRuntime.requested_preset`, none of which
changes); no migration of stored data; event and attribute shapes are user-visible contracts.

## Goals / Non-Goals

**Goals:**

- Make the preset applied at the end of a timed preset the desired preset in force at that moment,
  for expiry, for `cancel_timed_preset` and for every other end cause.
- Stop the timed preset from ever mutating the desired preset, so a preset selected during the
  timer becomes the desired preset and survives the end.
- Keep #1933 fixed without the write: the timed preset stays effective, including while the
  effective HVAC mode is `off`.
- Keep the manual-override revert (#1875) intact, with its own explicitly named field.
- Restore correctly, without migration, after an upgrade that carries the legacy
  `timed_preset_manager` attributes.

**Non-Goals:**

- No change to the `manual_override_duration_min` semantics beyond what the new rule implies (see
  D8).
- No new service, configuration option, event type or attribute section.
- No extraction of the timed preset into a plugin, no `vtherm_api` change.
- Not fixing the `over_climate_valve` recalibration lock that drops a preset command (Q-b); see
  Risk R7 for the statement that this design does not worsen it.

## Decisions

### D1 - The restoration target is the desired preset in force, and no snapshot is kept

`_end_timed_preset` stops writing a recorded preset for a plain timed preset. The effective preset
simply stops being forced, and `calculate_current_preset` falls back to `requested_state.preset`,
which is the desired preset in force at that instant. Nothing has to be captured at the start, so
nothing is captured.

Alternatives considered: (i) keep a snapshot but refresh it on every selection - rejected, it is the
same field written twice and it cannot tell a forced value from a user intention; (ii) compare the
snapshot with the requested preset at the end and restore only when unchanged - rejected, this is a
special-case flag that reproduces the anomaly whenever the two are equal by chance.

### D2 - `_original_preset` is split: the timed-preset role is deleted, the override role is renamed

`set_timed_preset` no longer captures the field (L186-188 deleted) and the field is renamed
`_manual_override_revert_preset`. Its capture in `start_manual_override` (L227-228) and its
restoration in `_end_timed_preset` (L449-451) stay, guarded so that only a manual-override lineage
writes back. The presence of the field becomes the single discriminator between "this timed preset
belongs to a temporary manual change" and "this is a plain timed preset", so no new boolean is
introduced.

Alternatives considered: (i) delete the field entirely - rejected, it breaks #1875
(`test_manual_override_expiry_restores_original`); (ii) keep the field and add an
`is_from_manual_override` flag - rejected, redundant with the field's presence.

### D3 - #1933 is solved by removing the `off` guard in `calculate_current_preset`

Delete `and self._current_state.hvac_mode != VThermHvacMode_OFF` from `state_manager.py` L241. The
timed preset then sets the effective preset in every effective mode, including `off`, so
`preset_mode` and `target_temperature` stay the timed preset ones while the thermostat is off.
Because `target_temperature` derives from the effective preset through
`update_current_temp_from_requested`, the value consumed by the auto start/stop plugin is the timed
preset temperature again, which is what #1933 needed.

D1 and D3 are a pair, not independent choices, and the pairing was verified by execution:

| timed preset set while `off` | effective preset / target | behaviour |
| ---------------------------- | ------------------------- | --------- |
| today (write in `_activate`) | `comfort` / 19° | #1933 fixed |
| D1 alone (write removed, guard kept) | `eco` / 17° | **#1933 regressed** |
| D1 + D3 (write removed, guard removed) | `comfort` / 19° | #1933 preserved, #2384 fixed |

The middle row is why D3 cannot be dropped: the `off` guard, not the branch itself, is what used to
hide the timed preset from `calculate_current_preset`. Note that today's `comfort` under `off` comes
from the write populating `requested_state`, not from the branch being taken - the branch is skipped
today. The end state is what matters and it is byte-identical with D1 + D3.

Alternatives considered: (i) keep the write in `_activate` for the `off` case only - rejected, it
reintroduces exactly the silent overwrite of the desired preset that #2384 reports, in the one mode
where the user is most likely to change the preset; (ii) a manager-held "effective preset override"
consulted by `calculate_current_preset` - rejected, it adds a new piece of state to persist and
restore for a result one removed condition already gives; (iii) deriving the preset from
`timed_preset_manager.timed_preset` in every branch of `state_manager` - rejected, it duplicates
the same test in each branch and would need the same `off` guard removal anyway.

### D4 - No hook is added to the preset command path

Once the timed preset stops writing `requested_state.preset`, `async_set_preset_mode_internal` is the
only writer of the desired preset on that path, and the timed preset keeps the effective preset
until its end. A selection made during the timer is therefore naturally the preset applied
afterwards. `base_thermostat.py` does not grow.

### D5 - Every field describing the preset applied at the end reports the desired preset

`timed_preset_manager.original_preset` and the `start` event's `original_preset` are replaced by a
live read through a small helper `_reported_original_preset` on the manager: the override revert
target when a manual-override lineage exists, else `vtherm.requested_state.preset`. Keys and event
names keep their spelling - renaming them would break automations - and their meaning is
re-documented. The `end` event's `restored_preset` already reads `requested_state.preset` for the
non-resume case and needs no change.

Alternative considered: drop `original_preset` from the payload - rejected, it is a user-visible
contract, and the requirement asks for the field to report the desired preset, not to disappear.

### D6 - The runtime snapshot tuple keeps its shape and its position

`capture_runtime_state` / `restore_runtime_state` keep an 8-wide tuple; the third element, formerly
`_original_preset`, now carries `_manual_override_revert_preset`. `external_demand.py` only copies
and restores the tuple, but `tests/test_external_runtime_contracts.py::test_external_demand_failure_restores_requested_and_timed_state`
compares it by equality, so the width must not change.

### D7 - `force_changed()` remains the recalculation trigger

`update_states` only recalculates when `requested_state.is_changed` is true. `set_timed_preset` and
`_end_timed_preset` keep calling `requested_state.force_changed()`, which never bumps the revision.
A consequence to accept: `set_timed_preset` no longer changes `requested_state.preset`, so it no
longer bumps the revision and no longer fires the revision listener that releases the bounded
expiration holds. That is correct - a forced effective preset is not a change of intention - and
`test_hold_deferred_expiration_ignores_newer_preset` already relies on the explicit release.

### D8 - Q-a: with `manual_override_duration_min = 0` the end applies `none`

`can_start_manual_override` returns false when the duration is not positive, so
`async_set_temperature` falls through to `requested_state.set_preset(VThermPreset.NONE)`. Under D1
that `none` is the desired preset and is what the timer applies at its end. The principle is the one
the user decided: an explicit user request is memorised in the requested state and takes effect when
the feature that had precedence ends, as already happens for window detection, load shedding and
safety. The asymmetry with a positive duration is deliberate and is not smoothed over: with a
positive duration the manual change is explicitly temporary, it is represented by a timed `none`
override carrying a revert target, and the override restores the displaced desired preset; with a
zero duration nothing is temporary and the manual request persists past the timed preset.

### D9 - Failure paths are not restructured

The expiration holds, the legacy pause, the overdue reconciliation, the stale-callback guard and the
external-demand rollback keep their code. They only lose, transitively, the writes that D1 and D2
remove, which is what makes them apply the desired preset.

## Code impact

### `custom_components/versatile_thermostat/feature_timed_preset_manager.py`

| Symbol | Change |
| --- | --- |
| Module/class docstring (L37) | Replace "the original preset (from requested_state) is restored" by the new rule: the timed preset never changes the desired preset, the desired preset in force applies at the end. |
| `__init__` field `_original_preset` (L52) | Rename to `_manual_override_revert_preset`, documented as "the desired preset displaced by a temporary manual change". |
| `restore_state` (L91-144) | Delete the `requested_state.set_preset(self._timed_preset)` write (L130-132) and its #1933 comment. Read the legacy attribute key `original_preset` into `_manual_override_revert_preset` **only when `is_manual_override` is true**, otherwise leave it `None` (see Migration Plan). |
| `set_timed_preset` (L165-196) | Delete the capture (L186-188). Add `self._manual_override_revert_preset = None` next to the existing override clearing: replacing an override by a new timed preset drops the lineage, so the end applies the desired preset. |
| `start_manual_override` (L208-237) | L227-228 now writes `_manual_override_revert_preset = previous_preset`. Behaviour unchanged, including "a second manual change keeps the target". |
| `_activate_timed_preset` (L239-282) | Delete the `requested_state.set_preset(preset)` write (L247-249) with its comment; explain *why* in the docstring: the effective preset is derived by `StateManager`, the desired preset is owned by the user. Keep the timer, the event log, `force_changed()`, `update_states(force=True, ...)` and `update_custom_attributes()`. Replace `"original_preset": str(self._original_preset)` by `"original_preset": str(self._reported_original_preset)`. |
| `_end_timed_preset` (L423-486) | Rename the snapshot local. The restore becomes `if not resume and override_revert_preset is not None: requested_state.set_preset(override_revert_preset)` - only an override lineage writes back, a plain timed preset writes nothing. Keep `force_changed()` and `update_states(force=True)`. Keep `restored_preset` as `str(resume_preset if resume else requested_state.preset)`. In the resume branch rename the re-set field. |
| `_reset_state` (L548-557) | Rename the cleared field. |
| `capture_runtime_state` / `restore_runtime_state` (L565-592) | Rename the third tuple element; shape, order and width unchanged (D6). |
| `add_custom_attributes` (L594-608) | `"original_preset"` now reports `_reported_original_preset` (live read). Section name `timed_preset_manager` unchanged (`tests/test_unrecorded_attributes.py` recorder exclusion). |
| New `_reported_original_preset` property | Returns the revert target when set, else `self._vtherm.requested_state.preset`, with a docstring stating it is a live prediction at start and a fact in the attributes. |

Intended signature: `@property def _reported_original_preset(self) -> VThermPreset | None`.
`_end_timed_preset(self, cancelled: bool = False) -> None` and `_activate_timed_preset(self, preset, end_time, duration_minutes, command_cause: str | None = None) -> None` keep their signatures.

### `custom_components/versatile_thermostat/state_manager.py`

`calculate_current_preset` (L207-251): remove the `and self._current_state.hvac_mode != VThermHvacMode_OFF`
condition at L241 and update the docstring. Nothing else moves: overpowering (L225) and safety
(L229) stay above and keep their own `off` guard, the frost central mode branch (L233) stays above
the timed preset, and the `else` branch still propagates the desired preset when no timed preset is
active. `calculate_current_target_temperature` and `update_current_temp_from_requested` are
untouched and now compute `find_preset_temp(current_state.preset)` under `off` as well, which is the
value auto start/stop consumes.

### `custom_components/versatile_thermostat/base_thermostat.py`

No change (D4). The wiring at L393-411, `async_set_preset_mode`, `async_set_preset_mode_internal`,
`async_set_temperature`, `update_states`, `find_preset_temp` and the two service methods are read
only by this design.

### `custom_components/versatile_thermostat/external_demand.py`

No change. `capture_runtime_state`/`restore_runtime_state` are called with the same tuple, and
`cancel_without_revert(cause="external_demand")` already ends without writing any preset: with D1 it
is now literally true that no preset is re-applied.

### `custom_components/vtherm_api` and `documentation/`

No API change. Documentation of the five languages is out of scope of this design but must be
updated for `original_preset`, `restored_preset` and the cancellation wording; see Migration Plan.

## State, persistence and semantics

- New thermostat state: none. The desired preset remains the only user intention; the effective
  preset remains derived.
- Persisted data: the `timed_preset_manager` section keeps its keys, with `original_preset` now
  meaning "the preset the thermostat applies when the timed preset ends". `requested_state` and
  `current_state` sections are unchanged, and the desired preset restored from `requested_state` is
  the restoration target by construction.
- `versatile_thermostat_timed_preset_event`:
  - `start`: `preset` is the forced preset, `original_preset` is now the live prediction of the
    preset applied at the end, `manual_override` unchanged.
  - `end`: `preset` is the forced preset that ended, `cause` unchanged (`expired`, `cancelled`,
    `preset_selected`, `external_demand`, `underlying_setpoint`), `restored_preset` is the desired
    preset in force, or the resumed preset when a timed preset is resumed.
- `timed_preset_manager` attributes: `is_active`, `preset`, `end_time`, `remaining_time_min`,
  `is_manual_override`, `resume_preset`, `resume_end_time` unchanged; `original_preset` re-read live.
- Priority chain of the effective preset is unchanged except for the `off` guard: overpowering >
  safety > frost central mode > timed preset > desired preset.
- `preset_selected` cancellation and `external_demand` end are unchanged.

### F1-F4 trace (override 15 min, desired `eco`, timed `comfort` 30 min at t=0, `set_temperature(20.5)` at t=10)

| Step | Before (measured on `main`) | After |
| --- | --- | --- |
| F1 t=0, timed `comfort` starts | req=`comfort`, orig=`eco`, effective `comfort` | req=`eco`, revert target None, effective `comfort` |
| F2 t=10, manual change | req=`none`, override=True, resume=`comfort` | req=`eco`, override=True, resume=`comfort`, revert target `eco` |
| F3 t=25, override expires, resume | req=`comfort`, orig=`eco`, effective `comfort` | req=`eco`, revert target `eco`, effective `comfort` |
| F4 t=30, resumed timed ends | req=`eco` | req=`eco` (revert write idempotent) |

`_resume_preset` / `_resume_end_time` semantics are untouched.

```mermaid
sequenceDiagram
    participant U as User
    participant BT as BaseThermostat
    participant TP as FeatureTimedPresetManager
    participant SM as StateManager
    U->>BT: service set_timed_preset("comfort", 30)
    BT->>TP: set_timed_preset (desired preset untouched)
    TP->>TP: _activate_timed_preset (no requested_state write), force_changed
    TP->>BT: update_states(force=True)
    BT->>SM: calculate_current_state
    SM->>SM: calculate_current_preset (timed preset wins, off included)
    U->>BT: climate.set_preset_mode("boost")
    BT->>TP: cancel_manual_override_without_revert(boost) (no-op)
    BT->>BT: async_set_preset_mode_internal -> requested_state.preset = boost
    Note over TP: end time unchanged, effective preset still comfort
    TP->>TP: _async_timed_preset_expired (stale-callback guard)
    TP->>TP: _end_timed_preset (no write for a plain timed preset)
    TP->>BT: update_states(force=True)
    SM->>SM: fallback to requested_state.preset = boost
```

## Failure modes and their handling

- **Restart during the timer.** `get_my_previous_state` restores `requested_state` (the desired
  preset) from `ATTR_REQUESTED_STATE`; `restore_state` re-arms the timer and no longer writes
  anything, so the effective preset is `comfort` again through the guard-free
  `calculate_current_preset` and the desired preset stays `boost`. A timer that expired while
  offline is not re-armed; `refresh_state` ends it during initialization
  (`init_underlyings_completed`), which applies the desired preset.
- **Timer callback racing a selection.** A selection during the timer does not move the end time,
  so `_async_timed_preset_expired`'s `expiration != _timed_preset_end_time` guard is unaffected. If
  the selection lands first it becomes the desired preset and is applied by the end; if the end
  lands first the timed preset is gone and the selection is an ordinary selection. Both orders end
  in the same observable state.
- **Expiration holds.** `async_hold_preset_expiration`, `async_release_preset_expiration`,
  `release_expiration_holds_on_intention_change`, the 30 s cap and the overdue reconciliation are
  unchanged; the end they trigger now applies the desired preset by D1. A selection made during a
  hold releases the generic holds through the revision listener - the selection is a real intention
  change, unlike `set_timed_preset` which is now a no-op on the revision (D7).
- **External demand.** `cancel_without_revert(cause="external_demand")` ends without any write and
  the demand's own `requested_state.set_preset(NONE)` is the desired preset; no timer revival. The
  runtime snapshot rollback path keeps working (D6).
- **Overdue expiration at startup with a legacy snapshot.** Handled by the migration rule below.

## Migration Plan

- No configuration, service or storage schema change: the thermostat attributes keep their keys, so
  nothing has to be rewritten and no version gate is needed.
- A stored `timed_preset_manager` section written by an older version is read as follows:
  - `original_preset` is **kept but redefined**; on restore it is mapped to
    `_manual_override_revert_preset` only when `is_manual_override` is true, and ignored otherwise.
    A thermostat upgraded in the middle of a plain timed preset therefore drops the stale pre-timer
    snapshot and ends on the desired preset, which is the intended behaviour of this change, and a
    thermostat upgraded in the middle of an override keeps its revert target.
  - A thermostat upgraded in the middle of a resumed timed preset has `is_manual_override` false and
    loses nothing observable: the desired preset restored from `requested_state` is the value the
    override would have restored.
- The user-visible documentation of the five languages and `reference.md` must be updated for
  `original_preset`, `restored_preset` and the cancellation wording; that is a documentation task,
  not a compatibility risk.
- Rollback: reverting the commit restores the previous behaviour; whatever timed preset is active at
  that moment is restored from the same attributes, since no key was renamed.

## Risks / Trade-offs

- **R1 - A preset selected during the timer now survives the end, silently for existing
  automations.** → Mitigation: this is the specified behaviour and the `start`/`end` events plus the
  proposal's BREAKING note make it visible; the `end` event's `restored_preset` reports the applied
  preset.
- **R2 - The timed preset becomes effective under `off`.** → Verified by execution that D1 alone
  regresses #1933 (effective preset back to `eco` / 17°) and that D1 + D3 restores `comfort` / 19°,
  i.e. the same values as today. `preset_mode`, `target_temperature` and the auto-start/stop input
  are therefore unchanged for every non-`off` case and equal to today under `off`. D3 is a
  prerequisite of D1, not an optional refinement. The override of the whole chain by overpowering,
  safety and frost central mode is preserved because their branches precede the timed one.
- **R3 - The override revert write becomes idempotent.** → It is kept as the explicit expression of
  the override contract and is guarded to the override lineage; the actual temperature revert is
  performed by `update_current_temp_from_requested`, which recomputes
  `find_preset_temp(current_state.preset)` once the effective preset is back.
- **R4 - Losing the `original_preset` key would break automations.** → The key is kept, only its
  meaning is redefined; no key is renamed in the attributes or in the events.
- **R5 - A restart during a resumed timed preset loses the revert target.** → Harmless: the
  restored desired preset is the same preset (see Migration Plan).
- **R6 - Event loop performance.** → Per-tick cost of this design is **zero**: one boolean condition
  is removed from a branch of `calculate_current_preset` that is already evaluated at every cycle,
  and two `requested_state` writes disappear. No I/O, no new timer, no extra state write, no
  additional recalculation; the number of `update_states(force=True)` calls is unchanged.
- **R7 - `over_climate_valve` recalibration lock (Q-b).** → `async_set_preset_mode` is dropped before
  any state mutation while the recalibration runs. That loss path is untouched and is not worsened:
  this design adds no new place where a preset command can be discarded. It remains out of scope.
- **R8 - The `start` event's `original_preset` is a prediction.** → A selection after the start makes
  the prediction obsolete. Mitigation: the attribute is a live read and the `end` event is
  authoritative, which is what the requirement asks for.

## Requirement-to-design mapping

| Requirement (spec delta) | How it is met |
| --- | --- |
| Desired preset preserved for the whole duration - effective preset is the timed preset | D1 removes the write; D3 keeps the timed preset effective in every mode. |
| Desired preset preserved - manual override preserves the desired preset | D1 + D2: the override no longer writes `none` into `requested_state` (it only sets the effective preset through its timed `none`), so the desired preset is untouched. |
| Preset applied at the end - no selection during the timer | D1: the `else` branch of `calculate_current_preset` re-applies the unchanged desired preset. |
| Preset applied at the end - expiry applies the desired preset in force | D1. |
| Preset applied at the end - cancellation applies the desired preset in force (`cancelled`) | `_end_timed_preset(cancelled=True)` no longer writes a snapshot; `cause` unchanged. |
| Preset applied at the end - a preset held before the timer is not re-applied | D1 + D2: no capture exists for a plain timed preset. |
| Preset applied at the end - event and attribute fields report the preset applied | D5 (`_reported_original_preset`, `restored_preset` already live). |
| Preset applied at the end - manual temperature change sets the desired preset (`duration = 0`) | D8. |
| Preset selected during a timer survives - expiry, cancellation, equal to the timed preset | D1 + D4: the selection is the only writer of the desired preset and the end does not overwrite it. |
| Repeated start keeps the desired preset - no resurrection, keeps a selection | D1; `set_timed_preset` no longer captures and clears the override lineage. |
| Requested HVAC mode change survives the end | Untouched: the end writes only a preset, never a HVAC mode. |
| External demand ends without restoring a preset (`external_demand`) | `cancel_without_revert` already writes nothing; D1 makes the absence literal. |
| MODIFIED - Timed preset application and cancellation (no overwrite, desired preset at the end) | D1, D3, D5. |
| MODIFIED - Timed preset set while the effective HVAC mode is `off` still applies later | D3: the guard removal is exactly this scenario, and the remaining 20 minutes show `comfort` because the timed preset is effective under `off`, then `eco` at the end. |
| MODIFIED - Manual override duration and resumption, incl. resumed preset ends on the desired preset and selection during an override is final | D2: the revert target is the displaced desired preset, restored at the end of the lineage; `cancel_manual_override_without_revert` unchanged. |
| MODIFIED - Persistence and restoration (expired during restart, selection survives a restart) | Migration Plan and Failure modes: nothing is written on restore, so the desired preset from `ATTR_REQUESTED_STATE` is authoritative. |
| MODIFIED - Bounded expiration holds apply the desired preset, selection during a hold is applied after the release | D9: the hold code is unchanged; the release ends with D1, and a selection releases the holds through the revision listener. |

## Test plan

Existing tests that must change, and why:

- `tests/test_timed_preset.py`
  - `test_timed_preset_manager_set_timed_preset`: `set_preset.assert_called_once_with(BOOST)` becomes
    `assert_not_called()`; the `original_preset == ECO` assertion still holds (live read of the
    unchanged desired preset).
  - `test_timed_preset_manager_cancel_timed_preset`: `set_preset.assert_called_with(ECO)` becomes
    `assert_not_called()`.
  - `test_restore_state_with_active_timed_preset`: `set_preset.assert_called_once_with(BOOST)`
    becomes `assert_not_called()`.
  - `test_hold_blocks_expiration_until_last_release`: `set_preset.assert_called_with(ECO)` becomes
    `assert_not_called()`.
  - `test_restore_state_with_expired_timed_preset`, `test_hold_intention_change_releases_without_synchronous_revert`,
    `test_hold_deferred_expiration_ignores_newer_preset`: unchanged, they already assert no write.
  - Verified by execution: applying the D1 and D2 removals to the code fails exactly these four
    tests and no others in this file.
- `tests/test_manual_override.py`: rename the field in the assertions
  (`_original_preset` -> `_manual_override_revert_preset` at the places that assert it);
  `test_start_manual_override_from_preset` asserts `requested_state.preset == NONE` after the
  override start, which was the removed write - it becomes `requested_state.preset == COMFORT` plus
  `manager.timed_preset == NONE`; `test_manual_override_over_timed_preset_resumes` asserts
  `requested_state.preset == BOOST` after the resume, which becomes the unchanged desired preset;
  `test_set_timed_preset_replaces_manual_override` asserts the revert target survived, which becomes
  `is None` (the lineage is dropped); `test_manual_override_expiry_restores_original`,
  `test_manual_override_over_timed_preset_expired_resume` and
  `test_cancel_timed_preset_during_manual_override` keep their expected end preset, reached through
  the revert write (idempotent in these fixtures) rather than through the removed capture.
  - Verified by execution: deleting the `start_manual_override` capture (L226-228) as well as the
    timed-preset one additionally breaks `test_restore_manual_override_expired_with_stale_resume`
    and `test_restart_during_override_keeps_manual_target_and_reverts`. That capture is the override
    revert target and must be kept, which is exactly what D2 splits the field for.
- `tests/test_state_manager.py::test_state_manager_calculate_current_preset`: add the `off` cases
  (`off` + timed active -> timed preset; `off` + inactive -> desired preset kept).
- `tests/test_external_runtime_contracts.py`: no assertion changes expected -
  `test_timed_preset_expiration_is_an_internal_command` stays green because the fixture's desired
  preset is `comfort` and the end still emits exactly one internal `TIMED_PRESET` notification, and
  the rollback test keeps an 8-wide tuple.

New tests that must fail on `main`:

1. End-to-end `over_switch`, desired `eco`, `set_timed_preset("comfort", 30)`, then
   `async_set_preset_mode("boost")`, then force expiry: `requested_state.preset` is `boost` and the
   effective preset is `boost` (on `main` it is `eco`).
2. Same, with `cancel_timed_preset` instead of the expiry: `boost` applied and `cause: "cancelled"`.
3. Desired preset preserved: after `set_timed_preset("comfort", 30)`, `requested_state.preset` is
   still `eco` (on `main` it is `comfort`).
4. #1933 non-regression, using the `FakeAutoStartStopManager` harness of
   `tests/test_auto_start_stop.py`: the effective HVAC mode forced to `off`, `set_timed_preset("comfort", 30)`,
   then the auto-stop released - the effective preset is `comfort` and `target_temperature` is the
   `comfort` temperature, without a new service call.
5. Unit `StateManager.calculate_current_preset` with `hvac_mode == off` and an active timed preset
   returns the timed preset.
6. Manual override with `manual_override_duration_min = 0` during a timed preset: the manual target
   change leaves `requested_state.preset == none` and the end applies `none`.
7. Restart with a legacy `original_preset` attribute during a plain timed preset: after
   `restore_state` + `refresh_state`, the end applies the desired preset, not the legacy snapshot.

## Implementation steps

1. `feature_timed_preset_manager.py`: rename the field, delete the capture in `set_timed_preset`,
   delete the write in `_activate_timed_preset` and in `restore_state`, guard the restore in
   `_end_timed_preset`, rename in `_reset_state` and in the runtime tuple, add
   `_reported_original_preset`, use it in `add_custom_attributes` and in the start event. Update the
   module and class docstrings.
2. `state_manager.py`: remove the `off` guard in `calculate_current_preset` and update its docstring.
3. Update `tests/test_timed_preset.py` and `tests/test_manual_override.py` assertions and add the
   new unit tests (items 5, 6, 7 of the test plan).
4. Add the end-to-end and #1933 tests (items 1-4) and run the full suite.
5. Update `documentation/{en,fr,de,cs,pl}/feature-timed-preset.md` and `reference.md` for
   `original_preset`, `restored_preset` and the cancellation wording, plus the CHANGELOG.

## Open Questions

None that can block implementation. The two questions left open by the proposal are resolved: the
#1933 problem is solved by D3 and the `manual_override_duration_min = 0` behaviour is D8, as decided
by the user. Two points are reported for a decision in the change report rather than deferred here,
because they are wording, not design:

- The MODIFIED requirement keeps scenario names that say "restores previous preset" and "restores
  original preset" while its prose redefines them as the desired preset. Renaming them was attempted
  and rejected by `openspec validate --strict`, which requires a MODIFIED block to carry over the
  existing scenario names so that archiving never drops one; a rename belongs to a separate
  rename-aware step, not to this add/modify delta. The requirement prose carries the arbitration
  explicitly ("The scenario names that mention a previous or original preset designate that desired
  preset"), so no behaviour is left ambiguous;
- the `start` event's `original_preset` remains a prediction of the end value.
