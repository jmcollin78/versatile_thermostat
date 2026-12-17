# Design

## Context

See proposal.md - Why. `UnderlyingClimate._handle_climate_change` schedules a repair 2 seconds later when the device reports `off` and `heat` or `cool` is expected. `_repair` sends `set_hvac_mode` then `set_temperature`. The cap `MAX_MODE_REPAIR_ATTEMPTS` is counted in `_mode_repair_attempts`, with a one-shot warning flag `_mode_repair_warned`. Both are reset in three places that mean "the device is in the expected mode" (once in `_handle_climate_change`, twice in `_repair`) and when VTherm sends a new `heat` or `cool` command.

The repair only runs when the `repair_incorrect_state` option is enabled.

## Goals / Non-Goals

**Goals:**
- The number of mode repairs of a device that keeps falling back to `off` is bounded.
- A device that goes `off` once in a while stays repaired.

**Non-Goals:**
- No new option and no change to the cap value.
- No change to the repair of a device that is not in the expected mode after a restart.

## Decisions

**Reset by a stability window, not by "expected mode seen".** The counter and the warning flag are reset when a repair is about to be scheduled and the last repair sent is more than `MODE_REPAIR_STABLE_SEC` (300 s) old. The time is `self._thermostat.now`, like the rest of the file, so tests can drive it. `_last_mode_repair_at` is stored in `_repair` when the repair `set_hvac_mode` is sent. The reset on a new `heat` or `cool` command from VTherm stays.

**Alternative: reset only on a command from VTherm.** Rejected. A TRV that switches itself off once a week would use the cap up for good, and the thermostat would then stop repairing it until the next mode change.

**Why 5 minutes.** A flapping device repeats within seconds (2 s delay plus the device delay), so its repairs stay far inside the window and add up to the cap. 5 minutes is long enough to tell such a device from one that was stable, and short enough that a repaired device is protected again soon. It is a named constant, so it is easy to change.

**Dependency on `repair_incorrect_state`.** The cap only matters when the option is on. With the option off, no repair is scheduled and nothing changes.

## Risks / Trade-offs

- A device that falls back to `off` every few minutes is repaired about 3 times per window. This is accepted: it is bounded and slow.
- After the window, a flapping device gets 3 new repairs, then stops again with a new single warning.
