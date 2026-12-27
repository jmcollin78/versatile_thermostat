# Tasks

## 1. Central mode acknowledgement

- [x] 1.1 Update `CentralModeSelect.async_select_option()` to publish a valid selected mode immediately and schedule propagation without awaiting VTherms; verify with a focused selector test that the call returns while propagation is pending.
- [x] 1.2 Add a regression test for rapid successive central mode requests and verify the latest request remains the selector state.

## 2. Concurrent and coalesced propagation

- [x] 2.1 Implement generation tracking and concurrent VTherm notification in `VersatileThermostatAPI`; verify the no-sequential-await behavior with controlled async VTherm mocks.
- [x] 2.2 Implement stale-generation reconciliation so an older propagation cannot leave the latest mode unapplied; verify with overlapping mocked propagations ending out of order.
- [x] 2.3 Isolate VTherm notification exceptions; verify one failing VTherm does not prevent the remaining VTherms from receiving the mode.

## 3. Regression and integration verification

- [x] 3.1 Update or add focused tests in `tests/test_central_mode.py` and `tests/test_climate_deprecations.py`; verify all focused tests pass.
- [x] 3.2 Run the related central mode test files and re-read the final diff; verify no unrelated behavior or files changed.
