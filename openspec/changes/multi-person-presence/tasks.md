## Implementation

- [x] Update presence selector to allow multiple entities and preserve legacy scalar values.
- [x] Aggregate configured entity states on startup and on state changes, including missing and unavailable entities.
- [x] Follow configured entity renames and persist updated selections safely.
- [x] Publish aggregate unknown state through the presence binary sensor.
- [x] Preserve central inheritance, presence diagnostics, and central LLM snapshot behavior.
- [x] Add an optional template source to local and central presence configuration.
- [x] Track template dependencies, map results to Home/Away/Unknown, and combine sources using three-state OR.
- [x] Require at least one non-empty source when presence is enabled; validate template syntax.
- [x] Report `is_detected` only for confirmed Home and release template tracking on manager cleanup.

## Tests

- [x] Cover template output mapping, rendering errors, dependency updates, and listener cleanup.
- [x] Cover template-only configuration, list/template OR truth table, syntax validation, and no-source rejection.
- [x] Add a runtime test for entity-list and template composition through startup and live source changes.
- [ ] Run the new combined-source runtime test.
- [x] Verify unknown/unavailable presence is not reported as detected and does not select away temperatures.
- [x] Verify raw templates are excluded from LLM central configuration snapshots.
- [x] Add focused aggregation tests for present, all absent, unknown, empty selection, startup refresh, events, and no redundant updates.
- [x] Test entity removal and entity-ID rename behavior.
- [x] Test central and specific config flows, legacy scalar prefill, and central snapshot projection.
- [x] Test presence binary-sensor unknown behavior and verify that unknown aggregate state is not confirmed absence.
- [x] Run targeted tests for presence, binary sensors, config flow, central config, LLM snapshots, and state-manager behavior.
- [x] Run the full test suite.

## Documentation

- [x] Update presence and reference documentation in all supported documentation languages.
- [x] Update the selector translations in every UI translation file.
- [x] Add presence-template labels, descriptions, and validation translations in every UI translation file.
- [x] Document entity-list, template-only, and list-OR-template behavior in every user documentation language.
- [ ] Update the external dashboard schema contract.
- [x] Reconcile the requirement delta with `openspec/specs/presence-and-motion/spec.md` after verification.
