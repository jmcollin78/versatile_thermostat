# Support multiple presence sources

## Why

Presence detection needs to represent a household where any one of several people being home makes the thermostat occupied, while still allowing a complete custom condition such as occupancy gated by another sensor. The selected entities and custom condition must combine without treating uncertain input as confirmed absence.

## What changes

- Allow one or more presence entities, a template condition, or both in central and thermostat-specific configuration.
- Treat a non-empty entity list as Home if any selected entity reports `home` or `on`, Away only if all selected entities report `not_home` or `off`, and Unknown otherwise.
- Map template booleans and `on`/`home` or `off`/`not_home` results to Home/Away; other results and render errors are Unknown.
- Combine list and template results with three-state OR: Home wins, Away requires both sources to be Away, and all other combinations are Unknown.
- Preserve existing scalar and list entity configuration and supported entity domains.
- Keep away-temperature substitution tied to a confirmed aggregate absence.
- Expose Unknown aggregate state accurately through the presence binary sensor and do not report it as detected.

## Scope

This change updates the existing core presence feature. A template is a complete condition, not a filter over the entity list. It does not change preset temperature configuration, the manual `set_presence` service contract, motion detection, or how central presence settings are inherited.
