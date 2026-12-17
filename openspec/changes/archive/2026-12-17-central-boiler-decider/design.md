## Context

See proposal.md for the motivation. The central boiler manager decides in two places: when demand, thresholds or the command entity change (main decision), and when an activation delay ends (re-check). Both evaluated the threshold rule. The manager file is one of the large core files.

## Goals / Non-Goals

**Goals:** one decider at a time decides on or off; the core keeps executing; the path without a decider is unchanged, down to the log lines.

**Non-Goals:** no heating rule in the core (minimum on or off times, room weights), no new option or entity, one boiler only, no expiry of a decision, no combination of several deciders.

## Decisions

- **Registry on `VThermAPI`, one decider, remover returned.** Feature managers are per thermostat while the boiler is shared; two deciders would have no defined combination. Registration follows Home Assistant's provider pattern (it returns its remover, which `entry.async_on_unload` also runs after a failed setup). The plugin registers last in its setup, so a failed setup does not hand the boiler to it and back.
- **Synchronous answer, from memory.** An awaited decider would open a suspension point inside the decision and need a lock around the decision and the commands. Like the synchronous setpoint modifiers, there is no time-out; a blocking answer blocks Home Assistant, which the contract forbids.
- **Request carries the threshold decision and `is_on`.** The decider can combine its rule with the thresholds and see what the core did with its previous answers; counts, power and thresholds stay readable on their entities. Fields can be appended with a default.
- **Requested decisions are queued (`eager_start=False`).** A non-blocking service call starts its handler eagerly and a coroutine state listener starts eagerly: a decider following the boiler entity could otherwise run a decision inside the command of another one, before that one records the new state.
- **Logic in a separate module.** `central_boiler_decision.py` holds the decision; the manager grows by a few lines (the decision object, its accessor, the loaded flag, the two calls).
- **Only `Exception` is caught around the decider**, as for every plugin call of the core; a cancellation raised by a decider is not caught.
- **Hold during an unload, decider only.** If the thresholds decided while the central configuration is unloaded, a decision during the reload would switch the boiler to their state and, with the central boiler turned off (its manager is then no longer set up), leave it so. With a decider registered the decision returns the state the core last applied (`None` while unknown, which sends nothing and cancels a pending activation); without one the thresholds decide as always.
- **Answer applied only if the same decider is still registered**, so a decider removing itself while answering hands the boiler to the thresholds as any removal does.
- **Thread check in `vtherm_api`, at the plugin's call.** Home Assistant names the integration closest to the check, so the report names the plugin; Home Assistant checks again when the core schedules the decision.

## Risks / Trade-offs

- [A decider that blocks blocks the event loop] → forbidden by the contract, as for the synchronous modifiers.
- [Immediate activation asks the decider twice] → allowed: both answers agree unless its state changed, then the second wins and cancels the activation.
- [A plugin reload turns the boiler off and on, turning off has no delay] → documented; Home Assistant does not unload entries when it stops, so a stop or restart does not.
- [Turning the central boiler off does not reset its manager] → existing behaviour: the manager keeps its commands and its keep-alive keeps resending the last one until the feature is turned on again or Home Assistant restarts; with a decider the reload does not switch the boiler.
- [The ordering rests on requested decisions being scheduled] → a future blocking `call_service` would also need a lock around the decision and the commands.
