# Switch and Cycle Control

## Purpose

Defines proportional cycle scheduling, switch activation/deactivation timing guards, multi-switch staggering, inverted and virtual switch commands, keep-alive refreshes, energy accounting, and activity reporting for over-switch thermostats.

## Requirements

### Requirement: Cycle duration and minimum activation/deactivation timing
The cycle scheduler SHALL convert a requested power percentage clamped to `[0.0, 1.0]` over `cycle_min` into integer on and off durations in seconds, enforcing `minimal_activation_delay` first and then `minimal_deactivation_delay` using whole-second rounding (`round(duration) >= minimum`).

#### Scenario: On duration below minimal activation delay
- **GIVEN** a 5-minute cycle with `minimal_activation_delay` set to 10 seconds
- **WHEN** the requested power percentage yields a rounded on duration of 9 seconds
- **THEN** the scheduler forces the on duration to 0 seconds and keeps switches off for the cycle

#### Scenario: On duration equal to minimal activation delay after rounding
- **GIVEN** a cycle with `minimal_activation_delay` set to 10 seconds
- **WHEN** the requested power percentage yields an on duration of 9.6 seconds (rounding to 10 seconds)
- **THEN** the scheduler accepts activation and aligns the on duration to 10 seconds

#### Scenario: Off duration below minimal deactivation delay
- **GIVEN** a 5-minute cycle with `minimal_deactivation_delay` set to 15 seconds
- **WHEN** the requested power percentage leaves a rounded off duration of 10 seconds
- **THEN** the scheduler extends the on duration to the full cycle with 0 seconds off

### Requirement: Non-forced versus forced cycle updates
While a switch cycle with positive on time is running, non-forced control updates SHALL defer new cycle parameters until the end of the current cycle, whereas forced updates or updates during an idle cycle with changed parameters SHALL restart immediately.

#### Scenario: Mid-cycle temperature update without force
- **GIVEN** an over-switch thermostat currently running an active heating cycle
- **WHEN** a new room temperature arrives and triggers non-forced control with a different power percentage
- **THEN** the running cycle continues uninterrupted and the updated parameters take effect at the next master cycle restart

#### Scenario: Forced control update interrupts active cycle
- **GIVEN** an over-switch thermostat currently running an active heating cycle
- **WHEN** the user changes target temperature or preset, triggering a forced update
- **THEN** the active cycle is cancelled with its realized power reported and a new cycle starts immediately

### Requirement: Multi-switch circular staggering and elapsed-time guards
For multiple underlying switches with partial power (`0 < on_time < cycle_duration`), the scheduler SHALL stagger each switch evenly around the cycle (`i * cycle_duration / n`) and enforce strict unrounded elapsed minimum activation and deactivation delays before each switch transition.

#### Scenario: Two switches staggered across a cycle
- **GIVEN** an over-switch thermostat controlling two switches with a 10-minute cycle and 40% power
- **WHEN** a cycle starts
- **THEN** the first switch is scheduled to turn on at 0 seconds for 4 minutes and the second switch is scheduled to turn on at 5 minutes for 4 minutes

#### Scenario: Activation postponed by minimum deactivation delay
- **GIVEN** a switch that turned off less than `minimal_deactivation_delay` seconds ago
- **WHEN** the switch reaches its scheduled turn-on time with sufficient remaining on duration
- **THEN** activation is postponed until the minimum deactivation delay elapses and its off time is shifted within the cycle bounds to preserve on duration

### Requirement: Inverted and virtual switch commands
An over-switch thermostat SHALL support inverted switch polarity (swapping on and off commands and expected observed states) and custom virtual switch commands in `command/argument:value` format for non-switch underlying entities.

#### Scenario: Inverted pilot-wire switch command
- **GIVEN** an over-switch thermostat with `inverse_switch_command` enabled
- **WHEN** the thermostat requests heating on
- **THEN** the underlying switch receives the turn-off command and is considered active while its observed state is off

#### Scenario: Virtual switch service command
- **GIVEN** an over-switch thermostat targeting a `select` entity with configured on and off commands in `select_option/option:comfort` and `select_option/option:frost` format
- **WHEN** the cycle turns heating on or off
- **THEN** the thermostat invokes the configured service with its argument and value and matches observed activity against the configured state value

### Requirement: Switch keep-alive refresh
When a positive keep-alive interval is configured on an over-switch thermostat, the thermostat SHALL periodically re-send the last commanded on or off state to each underlying switch and apply exponential backoff when logging unavailable switch entities.

#### Scenario: Periodic keep-alive re-sends commanded state
- **GIVEN** an over-switch thermostat with `heater_keep_alive` set to 60 seconds and a switch commanded on
- **WHEN** 60 seconds elapse without a new cycle transition
- **THEN** the thermostat re-sends the turn-on command to that switch

### Requirement: Cycle energy accounting and HVAC action
At the end of each master cycle while not off, an over-switch thermostat SHALL accumulate energy once using total device power multiplied by realized cycle fraction and cycle duration without dividing by the number of underlying switches, and SHALL derive `hvac_action` from observed switch activity.

#### Scenario: Multi-relay energy accumulation
- **GIVEN** an over-switch thermostat with `device_power` of 2000 W controlling two switches over a 6-minute cycle at 50% power
- **WHEN** the master cycle completes
- **THEN** cumulative energy increases by 100 Wh (not divided by 2)

#### Scenario: Active switch reports heating or cooling action
- **GIVEN** an over-switch thermostat in `heat` mode
- **WHEN** at least one underlying switch is observed active
- **THEN** `hvac_action` is reported as `heating`, and becomes `idle` when all switches are inactive while still in `heat` mode
