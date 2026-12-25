## 1. Contract

- [x] 1.1 Decider contract, registration with its remover, typed errors and thread check in `vtherm_api` (0.15.0)

## 2. Core

- [x] 2.1 Decision module: decider or thresholds, fallbacks, identity check, log suffix
- [x] 2.2 Both decision points of the central boiler manager use it (main decision, end of the activation delay)
- [x] 2.3 Requested decisions scheduled after the caller; a request from inside the answer refused
- [x] 2.4 Central configuration unload: decider not asked, boiler state kept
- [x] 2.5 `vtherm_api` minimum raised to 0.15.0

## 3. Verification

- [x] 3.1 Tests without a decider and with one answering on and off, every trigger, negative cases, ordering, unload, real configuration
- [x] 3.2 The existing boiler tests pass, nine of their test doubles given an API without a decider; full suite in CI

## 4. Documentation

- [x] 4.1 User docs in every language, technical note, changelog
