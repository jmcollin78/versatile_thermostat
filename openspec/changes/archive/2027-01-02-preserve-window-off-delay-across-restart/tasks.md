# Tasks

## 1. Preserve the pending window-off delay

- [x] 1.1 Update `FeatureWindowManager` startup restoration and sensor reconciliation so a restored open state followed by an available closed sensor uses the full configured `window_off_delay`, while other startup synchronization remains unchanged; verify behavior with the focused manager tests.
- [x] 1.2 Add regression tests covering a restart with a restored open state and closed sensor, keeping the window detected until the full delay elapses, plus unchanged immediate reconciliation when no open state was restored; run `pytest -q tests/test_window_feature_manager.py`.

## 2. Document and maintain startup behavior

- [x] 2.1 Update `documentation/{en,fr,de,cs,pl}/feature-window.md` to explain that a pending close delay restarts in full after Home Assistant restart; verify all five language pages describe the same behavior.
- [x] 2.2 Update `.agents/context/runtime-flow.md` to reflect the window manager's restart reconciliation and run `python3 .agents/scripts/check_memory.py`.
