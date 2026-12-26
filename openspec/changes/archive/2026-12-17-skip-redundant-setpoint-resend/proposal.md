# Proposal

## Why

When an `over_climate` thermostat switches an underlying climate to `heat` or `cool`, a check runs 2 seconds later and always sends `set_temperature`, even when the device already reports the commanded setpoint. Some devices beep on every command (split air conditioners behind Zigbee2MQTT), so each start-up beeps twice. The check exists for devices that lose or ignore the first setpoint, so it must stay, but it only has to send what the device is missing.

This change is carried by the same branch and pull request as the restart-mode work (PR #2325), because it modifies the check that work introduced. It addresses issue #2336.

## What Changes

- The 2-second check compares the setpoint reported by the underlying with the setpoint the thermostat wants to send, and skips the `set_temperature` when they are equal.
- The setpoint is still sent when the reported setpoint differs, or when the device reports none.
- For devices with a target temperature range, both bounds are compared.
- A skipped send is reported to the plugins as already in place, not as a command.
- Unchanged: the check does nothing for an unavailable device; a device found in the wrong mode still receives the mode then the setpoint, both blocking; a mode still pending when the check runs still leaves with the setpoint.
- No new option, no configuration change, no new service.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `climate-control-and-self-regulation`: the requirement "Delayed setpoint resend after underlying mode change" describes a check that sends only what the device is missing, instead of an unconditional resend.

## Impact

- Code: `UnderlyingClimate` in `custom_components/versatile_thermostat/underlyings.py` (the delayed repair, plus a read of the reported setpoint).
- Tests: restart and repair tests of over_climate, including range devices, a device that rounds the setpoint, and a pending mode.
- Docs: `.agents/context/pitfalls.md` describes the 2 s check; the user and technical documentation are searched in the tasks for any wording of an unconditional resend.
- No change for users whose device reports a different or no setpoint. Users whose device already reports the setpoint stop receiving the second command.
