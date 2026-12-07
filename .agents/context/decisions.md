# Decisions

Adopted mechanisms and rejected approaches, with the reason. One row each; rewrite a row when the decision changes. Do not re-propose a rejected approach without new evidence.

## Adopted

| Decision                                                                                                                              | Reason                                                                                                                                   |
| ------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Features with a clear boundary are provided by plugins through `vtherm_api`; the core keeps generic contracts and hooks               | Smaller, more maintainable core; alternative implementations without core changes                                                        |
| External plugin demands use the automation lock explicitly; induced-command budgets use after-send reports and may overshoot          | Deterministic admission independent of retained HA user context; budget policy remains in plugins, not in the core                       |
| Proportional algorithms beyond TPI are plugins selected in the configuration                                                          | Advanced control (learned room models, other laws) evolves outside the core release cycle                                                |
| Auto TPI learns the TPI coefficients from bounded estimates of each window or cycle, without a thermal-model fit or an integral term | Light, predictable, understandable code; model-based regulation belongs to algorithm plugins                                             |
| Auto TPI Kint and Kext are weighted averages of bounded per-window / per-cycle estimates (Kint: geometric mean, estimate bounded to x/÷2), the starting values counting for 2 windows / samples (fixed, not configurable) | One estimate taken in unusual conditions must not replace the value; in simulation the Kint average reached the rule's fixed point 2-4x faster than the former constant x/÷1.15 step, stayed there from a right start (the step drifted off), with the same regulation; an average with estimates bounded to x/÷1.15 was far too slow |
| Auto TPI learns Kint from a setpoint reached without any Kint window (mean power minus the Kext loss share, over the rise speed and T_cl), only to lower it; no repair issue asks the user to lower Kint | A Kint far too high keeps the power high until the room is within the window gap, so windows alone never lower it; in simulation Kint came back within 2x of the rule's fixed point in 40-180 h from 3-8x, with less overshoot, and nothing changed when windows open |
| Agent memory in two tiers: versioned `.agents/context/` (current truth) and local `.agents/local/` (task work)                        | Long-term memory stays small and useful; session noise never reaches the repository                                                      |
| Deprecation of a core feature is announced inside the configuration forms, as a non-blocking note with a link to the replacing plugin | Users meet the information where they configure the feature; nothing is disabled, migrated or broken, so an existing entry keeps working |
| Plugin links used in translations are Python constants exposed as placeholders                                                        | A single source for 13 translation files; a wrong URL is fixed once and cannot drift between languages                                   |
| The follow-device-changes feature lives only in a plugin; the core keeps the generic external-demand and command-report contracts      | The policy (when to adopt a device setpoint or a device mode) changes far more often than the contracts it needs                        |

## Rejected

| Approach                                                 | Why                                                                                | Instead                                                              |
| -------------------------------------------------------- | ---------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| Model-based learning (thermal model fit) inside Auto TPI | Duplicates what algorithm plugins do, heavier code and behaviour harder to predict | Keep Auto TPI light; use an algorithm plugin for model-based control |
| Feature-specific code paths in the core for one plugin   | Couples the core to plugin internals                                               | A generic contract usable by any plugin                              |
| Holding Auto TPI Kint windows until Kext has been sampled in the session | With a starting Kext far too low, Kext is only learned near the setpoint, which the room reaches only once Kint rises: Kext and Kint never learn (simulation) | Kint windows from the first rise; Kint and Kext averages absorb the early bias |
