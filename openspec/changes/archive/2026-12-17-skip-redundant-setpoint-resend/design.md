# Design

## Context

See proposal.md for motivation. Current behavior on this branch:

- `UnderlyingClimate.set_hvac_mode(heat/cool)` sends nothing. It marks the mode as pending (`_mode_not_sent`) so that it travels as `hvac_mode` of the next `set_temperature`, and arms a one-shot timer of `resend_delay_sec` (2 s).
- The timer runs `_repair` under `restore_operation_context`, which marks the operation as deferred.
- `_repair` returns for a mode other than heat/cool or an unavailable device. It clears the pending mode, sends `set_hvac_mode` (blocking) when the reported state differs from the expected mode, then always calls `set_temperature`, blocking only after a mode command.
- `set_temperature` has an "already in place" guard that skips the call when the reported target equals the value to send. It requires an operation with a `demand_id` and `not is_deferred`. The repair is deferred, so the guard never applies to it.
- `thermostat_climate_valve.py` sends the setpoint when `is_mode_pending` is true, so a restart in heat or cool sends the mode and the setpoint in the same cycle. By the time the check runs the mode is therefore normally no longer pending.
- The reported setpoint is read by `underlying_target_temperature` from `target_temperature`, falling back to `temperature`. Range devices are sent `target_temp_low` and `target_temp_high` equal to the setpoint, and nothing reads those two attributes back.
- `clamp_sent_value` adapts a value to the device step and bounds. It is what `set_temperature` actually sends.

## Goals / Non-Goals

**Goals:**
- The check sends nothing when the device is in the expected mode and already reports the setpoint that would be sent.
- Every case where the device may have missed the command still sends: different setpoint, no reported setpoint, wrong mode, mode pending.
- A device whose rounding differs from the declared step receives at most one extra command per mode command, never a loop.

**Non-Goals:**
- Removing the check or adding an option to disable it.
- Changing the other callers of `set_temperature`, the regulation throttling, or the repair of an `off` reported later.
- Detecting that a reported state is stale. A state not yet updated after the command differs from the setpoint in the usual case, which leads to a resend, the safe direction.

## Decisions

**1. Decide in `_repair`, not in `set_temperature`.**
`_repair` already knows whether it sent a mode and whether the mode was pending, which `set_temperature` does not. It computes the value to send with `clamp_sent_value`, compares it with what the device reports, and returns without sending when they are equal.
Alternative rejected: relax the guard in `set_temperature` to accept deferred operations. That guard also serves other deferred senders (regulation retry, recalibration) whose setpoint must be sent whatever the device reports; the change would reach them without being asked for.

**2. The skip only applies when nothing else is due.**
The comparison happens only when the device is available, in the expected mode, and the mode was not pending when the check started. A pending mode is read before `_repair` clears it, and it forces the send, so that a mode the thermostat still owes the device is never left on a skipped check. A device in the wrong mode keeps the sequence mode then setpoint, even if the reported setpoint is right, because a device that went back to `off` may have dropped it.
This keeps the `is_mode_pending` send of the valve regulation intact: it still sends at the restart, and the check that follows finds the mode delivered and the setpoint reported.

**3. Compare both bounds for range devices.**
When the device supports a target temperature range, the reported low and high must both equal the value to send. This mirrors what `set_temperature` sends. A bound that is missing counts as different. For other devices the reported `target_temperature`, then `temperature`, is compared as `underlying_target_temperature` does. A missing value counts as different.

**4. Compare after step adaptation, with exact equality.**
The value to send is `clamp_sent_value(temperature)`, what the device would receive. A device that rounds 23.3 to 23.5 reports 23.5, which equals the value to send, so nothing is sent. A device whose real step differs from its declared step reports a value that differs from the value to send. The check then resends once. The timer is one-shot, so no loop is possible. Comparison uses a rounding to 6 decimals, as the surrounding code does, to avoid float noise.
Alternative rejected: a tolerance of half a step. It would hide a setpoint a lazy device really missed by one step.

**5. Report the skip as already in place.**
The skipped send is reported to the plugins with the existing "target temperature already in place" outcome, under the deferred operation, so plugins that follow the commands see why no command was sent. No new outcome kind is added.

**6. Keep the resend and give no option.**
The resend stays because some devices (lazy radiator valves) ignore a setpoint sent while they change mode. A per-thermostat option was rejected: it adds a setting every user must understand, and the skip already covers the complaint without changing what those devices receive. Removing the resend was rejected for the lazy devices.

## Risks / Trade-offs

- [A device reports the new setpoint before it applies it, and then drops it] → The check cannot see this. Accepted: the previous unconditional resend had the same blind spot for a device that drops a second command, and such devices are the ones the wrong-mode and different-setpoint paths cover.
- [A device that reports a rounded value different from the one the thermostat computes receives one extra command per mode command] → Accepted, bounded by the one-shot timer. A user who sees it can set the right target temperature step on the device.
- [The reported state is not updated yet at 2 s] → The values differ, so the setpoint is sent. The skip never relies on a stale value being equal by accident, except when the old and new setpoints are equal, in which case sending adds nothing.
- [The ordering of the skip and the pending-mode flag is easy to get wrong] → The pending flag is read before `_repair` clears it, and a test covers the pending case.

## Open Questions

- Should the skipped check be logged at debug level only, or also counted in the diagnostics? Debug only is assumed.
