# Proposal

## Why

A turn-on request issued while the window action holds the thermostat off can
be stored as its requested mode. The equipment can then start when window
protection ends, even when it was off before the window opened.

## What Changes

Add an optional Window setting to discard direct requests to start an off
thermostat during the processed window turn-off period. The setting is
disabled by default. It is available in both central and local Window settings.

## Capabilities

### Modified Capabilities

- `window-detection`: Make a direct start request subject to the active window
  turn-off protection when configured.

## Impact

The window manager determines whether a direct request can change an off
thermostat to an active mode. Climate services, inherited settings, docs and
tests reflect that policy. Existing configuration entries use the default.
