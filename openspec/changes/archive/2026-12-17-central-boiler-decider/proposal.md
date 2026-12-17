## Why

The central boiler is switched by two house-wide thresholds (number of active devices, total power), which cannot express installations whose rooms differ: a small underfloor room never reaches the power threshold alone, while a low threshold starts the boiler at every short call. A plugin that weighs room demands, or follows a heat source schedule, needs to take that decision while the core keeps executing it (commands, activation delay, keep-alive, binary sensor, event, the on periods read by Auto TPI).

## What Changes

- One plugin can register a central boiler decider through `vtherm_api` (0.15.0 or later). At each central boiler decision the core asks it and applies an on or off answer in place of the thresholds; a "no opinion" answer leaves the decision to the thresholds.
- The thresholds decide whenever the decider does not: none registered, a failure, an invalid answer, a decider removed (also while answering), and the core keeps the activation delay, deferred commands, keep-alive, event, binary sensor and on-period history for both.
- A decision requested by the decider runs after the caller returns, never nested inside another decision; a request made from inside the decider's own answer is refused.
- While the central configuration is unloaded (its reload, or its central boiler turned off), a registered decider is not asked and the boiler keeps the state the core last applied.
- The `NEW EVENT` log line of an activation or a deactivation names the decider when its answer was applied.
- No option, entity, attribute or translation is added; without a registered decider the behaviour is unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `central-mode-and-boiler`: the boiler decision can come from a registered decider; the thresholds decide otherwise; the startup guard covers both; the activation delay is cancelled when the decision turns off; the state is held during an unload.
- `plugin-runtime-contracts`: registration, removal and requests of a central boiler decider.

## Impact

- Code: a decision module beside the central boiler manager, the manager's two decision points, the core's `vtherm_api` runtime, the unload of the central configuration entry.
- Dependency: `vtherm_api>=0.15.0`.
- Docs: the central boiler page and the troubleshooting page in every language, the central boiler technical note, the changelog.
