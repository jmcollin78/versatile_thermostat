# Decisions

Adopted mechanisms and rejected approaches, with the reason. One row each; rewrite a row when the decision changes. Do not re-propose a rejected approach without new evidence.

## Adopted

| Decision                                                                                                                              | Reason                                                                                                                                   |
| ------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Features with a clear boundary are provided by plugins through `vtherm_api`; the core keeps generic contracts and hooks               | Smaller, more maintainable core; alternative implementations without core changes                                                        |
| Proportional algorithms beyond TPI are plugins selected in the configuration                                                          | Advanced control (learned room models, other laws) evolves outside the core release cycle                                                |
| Auto TPI learns the TPI coefficients from bounded estimates of each window or cycle, without a thermal-model fit or an integral term | Light, predictable, understandable code; model-based regulation belongs to algorithm plugins                                             |
| Auto TPI Kint and Kext are weighted averages of bounded per-window / per-cycle estimates (Kint: geometric mean, estimate bounded to x/÷2), the starting values counting for 2 windows / samples (fixed, not configurable) | One estimate taken in unusual conditions must not replace the value; in simulation the Kint average reached the rule's fixed point 2-4x faster than the former constant x/÷1.15 step, stayed there from a right start (the step drifted off), with the same regulation; an average with estimates bounded to x/÷1.15 was far too slow |
| Agent memory in two tiers: versioned `.agents/context/` (current truth) and local `.agents/local/` (task work)                        | Long-term memory stays small and useful; session noise never reaches the repository                                                      |
| Deprecation of a core feature is announced inside the configuration forms, as a non-blocking note with a link to the replacing plugin | Users meet the information where they configure the feature; nothing is disabled, migrated or broken, so an existing entry keeps working |
| Plugin links used in translations are Python constants exposed as placeholders                                                        | A single source for 13 translation files; a wrong URL is fixed once and cannot drift between languages                                   |

## Rejected

| Approach                                                 | Why                                                                                | Instead                                                              |
| -------------------------------------------------------- | ---------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| Model-based learning (thermal model fit) inside Auto TPI | Duplicates what algorithm plugins do, heavier code and behaviour harder to predict | Keep Auto TPI light; use an algorithm plugin for model-based control |
| Feature-specific code paths in the core for one plugin   | Couples the core to plugin internals                                               | A generic contract usable by any plugin                              |
