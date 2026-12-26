# Proposal

## Why

When an `over_climate` underlying reports `off` while `heat` or `cool` is expected, the thermostat repairs the mode, at most `MAX_MODE_REPAIR_ATTEMPTS` times. The attempt counter is reset each time the device is seen in the expected mode. A device that accepts `heat` and falls back to `off` a second later (an optimistic Zigbee integration, an automation that switches the TRV off) therefore never reaches the cap: VTherm sends a mode and a setpoint command every few seconds, without end.

## What Changes

- Seeing the device in the expected mode no longer resets the repair counter or the "giving up" warning flag.
- The counter and the flag are reset when the last repair is older than a stability window of 5 minutes, checked when a new repair is about to be scheduled.
- A new `heat` or `cool` command sent by VTherm still resets them.
- The time of the last mode repair sent is remembered to apply the window.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `climate-control-and-self-regulation`: adds a requirement bounding the mode repairs of a device that keeps falling back to `off`.

## Impact

- `custom_components/versatile_thermostat/underlyings.py`: `UnderlyingClimate._handle_climate_change` and `_repair`.
- `tests/test_overclimate_restart_commands.py`: new and adapted tests.
- The repair only runs when the `repair_incorrect_state` option is enabled.
