# Proposal

## Why

A preset selected with `climate.set_preset_mode` while a timed preset is running is accepted
and then silently discarded at expiry, because the timed preset restores a copy of the preset
that was captured before it started (jmcollin78/versatile_thermostat#2384, reproduced by
execution on `main` at `c888b7e`: `eco` → `set_timed_preset(comfort, 30)` →
`set_preset_mode(boost)` → expiry applies `eco`, `boost` is lost with no event explaining it).
The user documentation of the feature states, in all five languages, that the selected preset is
applied at expiry, while `openspec/specs/timed-presets/spec.md` is silent on the question. The
contract must therefore be written down first, so that the implementation can be brought in line
with it without ambiguity.

## What Changes

- Define the restoration target of a timed preset as the thermostat's **current desired preset**
  (`requested_state.preset`) in force when the timed preset ends, and never a copy of the preset
  that was selected before the timed preset started. The same rule covers expiry and an explicit
  `cancel_timed_preset`.
- State explicitly that the desired preset is **preserved for the whole duration** of a timed
  preset (and of a manual override), so that a preset selected during the timer survives its end
  and so that the timed preset never overwrites the user or external intention.
- State explicitly that a preset selected through `climate.set_preset_mode` during a timed preset
  becomes the desired preset and therefore survives the end of the timed preset.
- Keep the verified non-regressions as specified behaviour: a repeated `set_timed_preset` does not
  change the preset applied at the end (#1961), a restart re-arms an unexpired timer and settles an
  already-expired one with the desired preset (#1829), the manual override and its
  `preset_selected` cancellation keep their semantics, an external demand ends the timed preset
  with cause `external_demand` without restoring a preset, bounded expiration holds still defer the
  expiry, and a requested HVAC mode changed during the timer keeps priority after the end.
- **BREAKING** (behavioural, no API or configuration break): a timed preset no longer reverts to
  the preset captured at its start. An automation that relied on "the pre-timer preset comes back
  whatever happened during the timer" must now express its intent by selecting a preset during the
  timer, or re-select the preset after the end. The `start.original_preset` and
  `end.restored_preset` event fields and the `timed_preset_manager.original_preset` attribute keep
  their meaning: the preset applied at the end of the timed preset.
- Implementation consequence, for the design phase only and deliberately not specified here: the
  pre-timer snapshot recorded by the timed preset manager serves no purpose anymore and must go,
  without regressing #1933 ("Set timed preset doesn't work if auto-start/stop is activated",
  commit `653fa106`), which is precisely the reason the timed preset is currently written into the
  requested state.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `timed-presets`: the restoration target of a timed preset becomes the current desired preset, for
  expiry as well as for cancellation; the desired preset is preserved while a timed preset is
  active; new scenarios cover a preset selected during a timer, a repeated start, a restart during
  a timer, the end of a manual override, an end caused by an external demand, expiration holds and
  the requested-HVAC-mode non-regression.

## Impact

- Behaviour: `set_timed_preset`, `cancel_timed_preset`, the timed-preset end paths, the
  `versatile_thermostat_timed_preset_event` payload, and the `requested_state` attribute section of
  every thermostat that can run a timed preset.
- Code, to be detailed in `design.md`: `feature_timed_preset_manager.py` (start, end, cancellation,
  restart restore, expiration holds), the preset command path of `base_thermostat.py`
  (`async_set_preset_mode` / `async_set_preset_mode_internal`), and the `calculate_current_preset`
  priority chain of `state_manager.py` that keeps the timed preset effective until its end.
- Documentation: `documentation/{en,fr,de,cs,pl}/feature-timed-preset.md` and
  `documentation/{en,fr,de,cs,pl}/reference.md` for `original_preset`, `restored_preset` and the
  cancellation wording.
- Tests: `tests/test_timed_preset.py`, `tests/test_manual_override.py` and
  `tests/test_external_runtime_contracts.py` contain assertions on the current restore target and
  on `original_preset`; new tests must fail on the current `main` and existing suites must stay
  green.
- Compatibility: no configuration change, no new service, no migration. The user-visible events and
  attributes keep their shape, only the preset they report can differ.

## Open Questions

Left for the design phase (do not decide in this change):

- How to keep the #1933 fix (timed preset effective even when the HVAC mode is `off`, where
  `calculate_current_preset` does not consult the timed preset) once the timed preset no longer
  overwrites the requested preset.
- Whether a target temperature change performed during a timed preset while
  `manual_override_duration_min` is `0` must leave `none` as the desired preset applied at the end,
  or keep the previous preset. The general rule of this change says the former, which is a second,
  explicit behaviour change that no source documents today.
