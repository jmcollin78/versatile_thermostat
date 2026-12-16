# Presence and Motion

## Purpose

Defines presence tracking with away preset temperature substitution, manual presence override service, motion sensor delay state machine, and activity preset temperature switching.

## Requirements

### Requirement: Presence tracking and away temperature substitution
When presence detection is configured, the thermostat SHALL map `on`/`home` to present and `off`/`not_home` to absent (treating other states as unknown), expose a presence binary sensor, and substitute `_away` (or `_ac_away` in cooling mode) preset temperatures for every active preset other than `none` whose base temperature is strictly positive.

#### Scenario: Absence switches target temperature to away variant
- **GIVEN** a heating thermostat in `comfort` preset (`comfort_temp=20`, `comfort_away_temp=17`) with presence detection configured
- **WHEN** the presence sensor changes to `not_home`
- **THEN** the presence binary sensor reports `off` and the effective target temperature becomes 17 °C while the effective preset remains `comfort`

#### Scenario: Presence state forced via service
- **GIVEN** an unlocked thermostat with presence detection configured
- **WHEN** `versatile_thermostat.set_presence` is called with `presence: "off"`
- **THEN** the thermostat switches to absent state and immediately triggers forced heating or cooling control

### Requirement: Motion detection with on and off delays
When motion detection is configured with a motion sensor, `motion_preset`, and `no_motion_preset`, the thermostat SHALL wait `motion_delay` seconds before transitioning to motion detected, wait `motion_off_delay` seconds (defaulting to `motion_delay` when unset or zero) before transitioning to no motion, cancel pending inactivity timers if motion resumes, and expose a motion binary sensor.

#### Scenario: Motion resumes before off delay expires
- **GIVEN** a thermostat with active motion detection and `motion_off_delay` set to 300 seconds
- **WHEN** the motion sensor turns `off` and then turns `on` again after 60 seconds
- **THEN** the inactivity timer is cancelled and motion state remains `on`

#### Scenario: Sustained motion activates after motion delay
- **GIVEN** a thermostat with motion state `off` and `motion_delay` set to 30 seconds
- **WHEN** the motion sensor turns `on` and stays `on` for 30 seconds
- **THEN** the motion binary sensor reports `on` and triggers a state recalculation

### Requirement: Activity preset switching
When motion detection is configured, the thermostat SHALL include `activity` in its visible presets and, whenever `activity` is the effective preset, resolve target temperature from `motion_preset` while motion is detected and `no_motion_preset` otherwise (including AC and away temperature variants).

#### Scenario: Activity preset switches from eco to comfort on motion
- **GIVEN** a thermostat in `activity` preset configured with `motion_preset=comfort` and `no_motion_preset=eco`
- **WHEN** motion transitions from `off` to `on`
- **THEN** the effective target temperature changes from the `eco` temperature to the `comfort` temperature (or its `_away` variant if absent)
