# Tasks

## 1. Coordinate recalibration and repair

- [x] 1.1 Coordinate periodic and deferred climate repairs with the direct-valve exclusive operation through state restoration, including repairs already in flight; verify deterministic concurrency tests prevent repair commands from overwriting recalibration commands.
- [x] 1.2 Suspend checks without changing repair counts or cooldowns, including when suspension begins during a check; verify focused tests for both ordinary and cooldown states.
- [x] 1.3 Keep control cycles and other protections running, release coordination on failure or cancellation, and resume the existing repair policy after restoration; verify focused tests for each case and for other thermostat types.
- [x] 1.4 Document the repair suspension in every existing language of the valve recalibration documentation; verify the descriptions agree with the behavior and avoid claiming unrelated protections are suspended.

## 2. Integration verification

- [x] 2.1 Exercise periodic cycles during the opening and closing phases and verify no climate-mode or valve-position repair command is sent; verify the opening phase is not shortened by repair.
- [x] 2.2 Run the targeted repair, recalibration, underlying-hook, activity, and central-boiler tests; verify valve activity and boiler eligibility remain unchanged.
