# Issue 2384 review — a preset selected during a timed preset is lost at expiry

| Field           | Value                                                                                      |
| --------------- | ------------------------------------------------------------------------------------------ |
| Issue           | jmcollin78/versatile_thermostat#2384 (OPEN, no labels, no milestone, no assignee)           |
| Reported by     | Redstylt, on Versatile Thermostat 12.1.1, Home Assistant Core 2026.12.2                     |
| Reporter setup  | `over_climate_valve` with TPI and valve regulation, presets driven by a scheduler component |
| Reviewed on     | `main` at `c888b7e` (manifest `13.0.0-alpha1`)                                              |
| Type            | Defect — the implementation contradicts the documented behaviour                             |
| Recommendation  | **Retain (fix)**, specification delta required before implementation                        |
| Review state    | Report submitted for approval — specification and design not started                        |

## 1. Issue summary

The documentation of the timed preset states (in all five languages) that a preset selected while a
timed preset is running is applied when the timer expires:

> If you manually select a preset while a timed preset is active, the timer continues and the selected
> preset is applied when it expires.

The implementation does not do that. When the timer expires, the thermostat restores the preset that
was requested **before the timer started**, and the preset selected during the timer is silently
discarded.

Reported sequence:

1. thermostat in `eco`;
2. `versatile_thermostat.set_timed_preset` → `comfort`, 30 minutes;
3. during the timer, `climate.set_preset_mode` → `comfort` (or any other preset);
4. wait for the expiry.

**Expected:** the preset selected in step 3 applies.
**Actual:** `eco` is restored.

The reporter added a logbook timeline (Europe/Brussels) that makes the sequence explicit:

| Time     | Source                               | Call                                  | Resulting preset |
| -------- | ------------------------------------ | ------------------------------------- | ---------------- |
| 13:26:18 | VTherm (end of a previous timer)     | —                                     | `eco`            |
| 16:16:07 | User                                 | `set_timed_preset` `boost`, 60 min    | `boost`          |
| 16:16:10 | User                                 | `set_timed_preset` `comfort`, 30 min  | `comfort`        |
| 16:30:00 | Scheduler component                  | `climate.set_preset_mode` `comfort`   | `comfort`        |
| 16:46:10 | VTherm (timed preset expiry)         | —                                     | **`eco`** ❌     |

The reporter proposed two fixes and left the choice open:

- (a) while a regular timed preset is active, `async_set_preset_mode` updates `_original_preset` with the
  selected preset, so that the selected preset becomes the restore target;
- (b) restore `_original_preset` on expiry only when the requested state was not changed during the timer.

The report is well-formed: version, thermostat type, reproduction steps, expected/actual, logbook
timeline, code references and candidate fixes. No comments, no linked pull request, no duplicate found.

## 2. Sources and verified elements

### 2.1 Issue and history claims

- The claim "the code is unchanged in 13.0.0-alpha1 and on `main` (commit `1001de4`)" is **verified**:
  `1001de4` is an ancestor of `c888b7e`, and the diff between the two for
  `feature_timed_preset_manager.py`, `base_thermostat.py` and the timed-preset documentation is empty.

### 2.2 Code

- `custom_components/versatile_thermostat/feature_timed_preset_manager.py`
  - `::set_timed_preset` L186-188 captures `_original_preset` from `requested_state.preset` **only when
    no timed preset is active** (`if not self._is_timed_preset_active`).
  - `::start_manual_override` L226-228 captures `_original_preset` under the same guard.
  - `::_activate_timed_preset` L240-282 sets `requested_state.preset` to the forced preset, forces a
    state update and emits the `start` event carrying `original_preset`.
  - `::_end_timed_preset` L449-451 restores the remembered preset **unconditionally** on expiry or
    cancel: `if not resume and original_preset is not None: requested_state.set_preset(original_preset)`.
    The comment states this exists for the post-restart case, but the branch runs on every end.
  - `::cancel_timed_preset` L284-294 and `::cancel_without_revert` L522-546 also end the timed preset;
    the external-demand path uses the latter with cause `external_demand`.
- `custom_components/versatile_thermostat/base_thermostat.py`
  - `::async_set_preset_mode` L1734-1774: validates the preset, notifies the external command, calls
    `self._timed_preset_manager.cancel_manual_override_without_revert(vtherm_preset_mode)` — which returns
    early unless a **manual override** is active — then `async_set_preset_mode_internal`, which writes
    `requested_state.preset`. `_original_preset` is never touched.
- `custom_components/versatile_thermostat/state_manager.py::calculate_current_preset` L208-250
  - The effective preset chain is power > safety > frost > active timed preset > requested preset. This
    explains why the thermostat keeps displaying the timed preset during the timer while the requested
    preset already holds the selection: nothing is visible to the user until the expiry, which is what
    makes the loss silent.
- `custom_components/versatile_thermostat/vtherm_state.py`
  - `VThermState` carries a revision counter and a revision listener; a real requested-state change is
    therefore detectable during the timer.
- `custom_components/versatile_thermostat/thermostat_climate_valve.py::async_set_preset_mode` L483-488
  - `over_climate_valve` (the reporter's type) ignores preset commands while a valve recalibration holds
    the lock. Unrelated to this defect, but it means a selection can legitimately be dropped at that
    moment and must not be mistaken for this bug.

### 2.3 Behaviour reproduced by execution

A temporary end-to-end test (built on the existing fixtures, then deleted; the working tree was left
clean) reproduced the defect on the current `main`:

```
preset eco → set_timed_preset("comfort", 30) → climate.set_preset_mode("boost") at +10 min → expiry
DURING: displayed preset comfort, requested preset boost, attribute original_preset = eco
        (which is exactly the documented behaviour: the timed preset keeps priority)
AFTER : displayed preset eco, requested preset eco      ← the selection is lost
        assertion requested_state.preset == "boost" failed: assert 'eco' == 'boost'
```

The defect is therefore confirmed by both reading and execution, and it is not a documentation-only
discrepancy.

### 2.4 Specification and documentation

- `openspec/specs/timed-presets/spec.md` — "Timed preset application and cancellation" currently
  requires restoring the original preset on expiry and on `cancel_timed_preset`; the spec has **no
  requirement** about a preset selected during the timer. The specification baseline is silent, so the
  code cannot be called non-compliant today; the intent lives only in the user documentation.
- `documentation/{en,fr,de,cs,pl}/feature-timed-preset.md` — the note exists in all five languages
  (en L36, fr L36, de L36, cs L33, pl L36) and was deliberately reworded by commit `874680f8`
  (PR "Fix documentation on timed preset") from "the timer is cancelled" to "the timer continues and the
  selected preset is applied when it expires". The documented intent is recent and explicit.
- `documentation/*/reference.md` — `original_preset` is described as "the preset restored at the end of
  the timed preset". The `end` event field `restored_preset` is documented in
  `documentation/en/feature-timed-preset.md` L109-118 as "the preset restored after the end (can be
  `null` when a preset was selected manually)". Both descriptions would need review depending on the
  chosen fix.

### 2.5 Relevant history

| Commit     | Change                                                                                                        |
| ---------- | ------------------------------------------------------------------------------------------------------------- |
| `82b44b8e` | Original timed preset feature                                                                                 |
| `7ab9f1408`| Timed preset not restored after restart: introduces `_original_preset` and the explicit restore at the end     |
| `986f1493` | PR #1962 fix #1961: capture the original preset only when the timed preset is inactive (repeated starts)       |
| `9640ee85` | PR #2106 manual override: the restore is gated behind `not resume`                                            |
| `874680f8` | Documentation note changed to "the timer continues and the selected preset is applied when it expires"         |
| `731371b8` | Expiration notifier and bounded expiration holds                                                              |

Two earlier fixes are directly in the blast radius of any change: `7ab9f1408` (restart restore) and
`986f1493` (a second `set_timed_preset` must not overwrite the true restore target).

### 2.6 Test coverage

- `tests/test_timed_preset.py` (32 tests) and `tests/test_manual_override.py` (29 tests) cover expiry,
  cancellation, manual override, resumption and state restoration, but **no test** exercises "a preset
  selected through `climate.set_preset_mode` while a regular timed preset runs". `_original_preset` is
  asserted in several tests, both as the manager's internal value and inside the emitted `start` events,
  so a change of the restore-target semantics touches existing assertions.
- `tests/test_external_runtime_contracts.py::test_timed_preset_expiration_is_an_internal_command`
  asserts `requested_preset == "comfort"` after the expiry of a timed `comfort`, which constrains the fix.

## 3. Relevance and recommendation

**Retain and fix.** Arguments:

1. **Confirmed defect**, reproduced by execution, not an interpretation.
2. **Contradiction with the documented behaviour**, present in five languages, and the wording was
   deliberately chosen in a recent documentation fix: the user-facing contract is explicit.
3. **Silent data loss.** The selection comes from a user gesture or from a scheduler component
   (`climate.set_preset_mode`), i.e. an external intention. Because the timed preset has a higher display
   priority, the user sees the timed preset until the expiry and only notices the loss afterwards, with
   no event explaining that their selection was dropped (`end` event `cause: "expired"`,
   `restored_preset` = the pre-timer preset).
4. **Consistency.** The same paradox already exists for the timed preset itself: a selection made during
   the timer is accepted (`requested_state` is updated) and then discarded. Either it should be refused
   (and the user told so) or honoured; silently accepting then ignoring it is the worst option.
5. **Cost.** The defect is localised in one manager plus one call site; the fix is small, and the risk is
   contained by an existing and reasonably dense test suite.

Severity: **medium** (no safety impact, no device damage, but a documented feature misbehaves and a
scheduled intention is lost). Occurrence: **high** for anyone driving presets from a scheduler while the
timed preset feature is used, which is precisely the reporter's setup.

## 4. Proposed scope

### In scope

- Honour the documented rule for a **regular timed preset** (not a manual override): a preset selected
  while the timer runs becomes the preset restored at expiry.
- Decide and document the same question for the two other end paths, which share the same code:
  - `cancel_timed_preset` (documented today as "restores the original preset");
  - the end of a **manual override** interrupted by a preset selection (already specified: the override is
    cancelled without revert, cause `preset_selected`), which must keep its current semantics.
- Keep the `986f1493` guarantee: a second `set_timed_preset` during a timer must not overwrite the restore
  target (the pre-timer preset remains the target of the timer it started).
- Keep the `7ab9f1408` guarantee: after a Home Assistant restart, an expired timed preset restores the
  correct preset, and this restore must also honour any selection recorded during the timer.
- Update the OpenSpec baseline (`openspec/specs/timed-presets/spec.md`) with the missing requirement and
  scenarios, including the persisted/restored case.
- Update the user documentation in all five languages if the wording about `original_preset`,
  `restored_preset` or cancellation needs to change.
- Add the missing tests: selection during a regular timed preset (expiry), selection combined with a
  repeated `set_timed_preset`, selection during an expiration hold, selection in a manual override
  (non-regression), restart during a timer with a selection.

### Out of scope

- Redesigning the manual override semantics.
- Extracting the timed preset feature into a plugin and any `vtherm_api` contract change. The feature is
  a candidate for extraction, but this defect must not be used as a pretext to grow or reshape the
  contracts.
- Refactoring the priority chain in `state_manager.calculate_current_preset`.
- The `over_climate_valve` recalibration lock behaviour.

## 5. Impacts and risks

| Area | Impact | Risk | Mitigation |
| ---- | ------ | ---- | ---------- |
| `feature_timed_preset_manager.py` | Restore target must follow the selection recorded during the timer | Medium — the manager also serves manual override, cancellation and restart restore | Keep the three end paths (`expired`, `cancelled`, `preset_selected`) explicit and tested |
| `base_thermostat.py` (2740 lines) | Some hook is needed from `async_set_preset_mode` | Medium — the file must not grow, and `async_set_preset_mode` is on a hot user path | Prefer one call into the manager (a single well-named method), no new state in the thermostat |
| Regression vs `986f1493` / #1961 | A naive "update `_original_preset` on every selection" could also apply to `set_timed_preset` calls | High | The selection hook must be distinct from `set_timed_preset`; test both |
| Regression vs `7ab9f1408` / #1829 | Restart restore now depends on the selection recorded before the restart | Medium | Persist the selection with the existing `timed_preset_manager` attributes and cover it in a restore test |
| Manual override | Selecting a preset during an override already cancels it without revert (`preset_selected`) | Low | Non-regression tests exist (`tests/test_manual_override.py`); the new hook must be a no-op there |
| External demand | `cancel_without_revert` ends the timed preset with cause `external_demand` | Low | Untouched; verify it still does not restore |
| Expiration holds | A hold defers the expiry and a real intention change releases the holds | Medium — a selection during a hold now also changes the restore target | One test with a hold active, asserting the overdue expiry after release |
| Events and attributes | `start.original_preset` and `end.restored_preset` are user-visible contracts | Medium — automations may consume them | Decide the semantics explicitly, then align `documentation/*/reference.md` and the feature page |
| Specs and docs | Five languages plus the OpenSpec baseline | Low but mandatory | Covered by the exit criteria below |

Performance: the change adds at most one branch and one assignment in a user-command path; there is no
per-tick work, no additional state write and no new listener expected. If the design ends up needing a
detection of "requested state changed during the timer", the existing revision counter of `VThermState`
must be reused rather than a new mechanism.

## 6. Alternatives examined

| Option | Description | Pros | Cons |
| ------ | ----------- | ---- | ---- |
| **A. Selection updates the restore target** | While a regular timed preset is active, a preset selection becomes the value restored at expiry | Matches the documented sentence exactly; the visible outcome is intuitive; no change to cancellation semantics needed | Must not leak into `set_timed_preset` (would break #1961); the timed preset keeps priority until the expiry, so the user still sees the forced preset meanwhile |
| **B. Restore only if untouched** | On expiry, restore the pre-timer preset only when `requested_state` was not changed during the timer | Purely additive in `_end_timed_preset`; no new state; naturally survives a restart through the persisted requested state | Reintroduces the ambiguity of "which change counts" (temperature? preset? external demand?); a selection equal to the timed preset is a no-op change and would not be detected; behaviour depends on an invisible flag |
| **C. Documentation-only change** | Reword the note to "the timer keeps its own restore target; a selection is only effective after the expiry" | Zero code risk | Documents a paradoxical behaviour (the selection is accepted and then discarded), and reverts a deliberate wording fix; the reporter's use case (scheduler) stays broken |
| **D. Refuse the selection** | Reject `climate.set_preset_mode` while a regular timed preset is active | Consistent and explicit | A breaking behavioural change for automations that currently call it; not what the documentation promises |
| **E. Plugin-level solution** | Keep the core as is and let an external plugin reconcile | Fits the "lean core" direction | The defect is in core behaviour, not in a policy that a plugin could own; no plugin can rewrite the restore target without a new contract |

Recommendation to arbitrate in the specification phase: **option A**, because it is the only one that
matches the documented sentence without ambiguity, and because it keeps a single, explicit notion of
"restore target" per timed preset. Option B is preferable only if the design shows that option A cannot
be implemented without new state or without a regression on #1961.

## 7. Assumptions, decisions needed, open questions

### Verified facts

- The defect exists on `main` and in `13.0.0-alpha1`, and was reproduced by execution.
- The documentation states the opposite behaviour in five languages; the OpenSpec baseline is silent.
- No test covers the scenario; two earlier fixes constrain the solution.

### Assumptions (to be confirmed)

- A1. A preset selected while a **regular** timed preset runs is expected to survive the expiry, even if
  it is the same preset as the timed preset (the reporter's own logbook ends with such a no-op selection).
- A2. The `start` event's `original_preset` should keep describing the preset restored at the end, so it
  must reflect any later selection, or the field semantics must be redefined.
- A3. A widget or automation that reads the `timed_preset_manager.original_preset` attribute should see
  the effective restore target, not the value captured at the start.

### Decisions required before implementation

- D1. Fix strategy: option A or option B (see §6).
- D2. `cancel_timed_preset` semantics: keep "restore the pre-timer preset" (documented today) or also
  honour a selection made during the timer. The two paths currently share one code line.
- D3. Restart behaviour: when the thermostat restarts during a timer whose restore target was changed by a
  selection, the restore target must be persisted. Confirm that the existing attribute is the right
  carrier, or add one (with a migration-free default for existing stored states).
- D4. Event and attribute semantics for `original_preset`/`restored_preset` once D1 is decided.
- D5. Whether the wording "the timer continues and the selected preset is applied when it expires" must be
  refined to state what happens between the selection and the expiry (the timed preset keeps priority).

### Open questions

- Q1. Should a selection made during a **manual override** also change the restoration of the underlying
  timed preset? Today it cancels the override without revert, which is specified and documented; this
  behaviour must be preserved, but the interaction with the new restore target has to be written down.
- Q2. External demand can end a timed preset with `cancel_without_revert` and set `requested_state.preset`
  to `none`. Should such an end be treated as "untouched" for option B? For option A the question
  disappears, which is another argument for it.
- Q3. Is the `over_climate_valve` recalibration lock a second, independent way to lose a selection? The
  investigation says no for this issue, but it is worth a one-line note in the documentation.

## 8. Next steps and exit criteria

Next steps:

1. Approve this report.
2. Specification: add the missing requirement and scenarios to
   `openspec/specs/timed-presets/spec.md` (selection during a timer, cancellation, restart, holds).
3. Design: choose D1/D2/D3/D4, describe the hook needed from `async_set_preset_mode` without growing
   `base_thermostat.py`, the persistence carrier, the event/attribute semantics and the test list.
4. Convergence of specification and design (same scope, no blocking contradiction, testable solution).
5. Implementation, then post-development review.

Exit criteria for the development phase:

- The reproduced scenario yields the selected preset at expiry, for a regular timed preset.
- `set_timed_preset` called twice keeps the pre-timer preset as the target (#1961 non-regression).
- An expired timed preset restored after a restart uses the persisted restore target (#1829 non-regression).
- Selecting a preset during a manual override still cancels the override with cause `preset_selected`.
- A timed preset ended by external demand still does not restore any preset.
- The expiry holds still defer the expiry, and a selection releases the generic holds.
- The `openspec/specs/timed-presets/spec.md` baseline describes the new rule and its scenarios.
- Documentation is consistent in en, fr, de, cs and pl, and `documentation/*/reference.md` matches the
  final event and attribute semantics.
- The new tests fail on the current `main` and pass with the change; the existing timed preset, manual
  override and external runtime contract suites stay green.
