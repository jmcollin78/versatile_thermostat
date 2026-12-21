# Presence and Motion

## Purpose

Defines presence tracking with away preset temperature substitution, manual presence override service, motion sensor delay state machine, and activity preset temperature switching.

## Requirements

### Requirement: Presence tracking and away temperature substitution
The aggregate presence state SHALL be `Home`, `Away`, or `Unknown`. It SHALL be `Home` when at least one configured source confirms presence, `Away` only when every configured source confirms absence, and `Unknown` otherwise. `Away` SHALL mean confirmed absence; uncertain input SHALL be `Unknown`. When presence detection is not configured, the manager SHALL report `STATE_UNAVAILABLE`.

When presence detection is configured, it SHALL accept one or more presence entities, a template, or both. For a non-empty entity list, the list state SHALL be `Home` if any selected entity reports presence, `Away` only if every selected entity reports absence, and `Unknown` if no entity reports presence and at least one selected entity is `unknown`, `unavailable`, missing, or has an unsupported state. An empty list or blank template SHALL be treated as an unconfigured source; at least one source is required to configure presence detection.

A configured template SHALL be tracked and evaluated when its dependencies change. A rendered boolean `true`, or text `true`, `on`, or `home`, SHALL mean `Home`; a rendered boolean `false`, or text `false`, `off`, or `not_home`, SHALL mean `Away`. Text matching SHALL ignore case and surrounding whitespace. Other results and render errors SHALL mean `Unknown`. The rendered template result is authoritative: a template that must preserve an `unknown` or `unavailable` dependency SHALL explicitly return `Unknown` for that case.

When both the entity-list state and template are configured, their states SHALL be combined using three-state OR semantics: a `Home` result from either source means the aggregate state is `Home`; the aggregate state is `Away` only when both sources report `Away`; all other combinations mean `Unknown`. When only one source is configured, its state SHALL be the aggregate state. A template is a complete condition, not a filter over the entity list.

Home Assistant entities use different raw states: `person` entities report `home`/`not_home`, while `binary_sensor` and `input_boolean` entities report `on`/`off`. For entities and rendered templates, `home`/`on` mean `Home`, and `not_home`/`off` mean `Away`. In the code, these aggregate states are `STATE_ON`, `STATE_OFF`, and `STATE_UNKNOWN`, respectively.

The thermostat SHALL expose the aggregate state through its presence binary sensor and substitute `_away` (or `_ac_away` in cooling mode) preset temperatures for every active preset other than `none` whose base temperature is strictly positive only when the aggregate state is `Away`.

#### Source combination table

`Home`, `Away`, and `Unknown` correspond to `STATE_ON`, `STATE_OFF`, and `STATE_UNKNOWN`, respectively.

| Entity-list state | Template state | Aggregate state |
| --- | --- | --- |
| Home | Home | Home |
| Home | Away | Home |
| Home | Unknown | Home |
| Away | Home | Home |
| Away | Away | Away |
| Away | Unknown | Unknown |
| Unknown | Home | Home |
| Unknown | Away | Unknown |
| Unknown | Unknown | Unknown |

An unconfigured source is ignored. If both sources are unconfigured, presence detection is unconfigured and the manager state is `STATE_UNAVAILABLE`.

#### Scenario: Absence switches target temperature to away variant
- **GIVEN** a heating thermostat in `comfort` preset (`comfort_temp=20`, `comfort_away_temp=17`) with presence detection configured
- **WHEN** the configured sources confirm `Away`
- **THEN** the presence binary sensor reports `off` and the effective target temperature becomes 17 °C while the effective preset remains `comfort`

#### Scenario: One household member remains home
- **GIVEN** a heating thermostat with presence detection configured for two people
- **AND** one person reports `not_home` while the other reports `home`
- **WHEN** the first person's state changes
- **THEN** the aggregate state remains `Home`, the presence binary sensor reports `on`, and the active preset's normal temperature remains effective

#### Scenario: All household members are away
- **GIVEN** a heating thermostat in `comfort` preset (`comfort_temp=20`, `comfort_away_temp=17`) with presence detection configured for two people
- **AND** both people report `not_home`
- **WHEN** the second person changes to `not_home`
- **THEN** the aggregate state is `Away`, the presence binary sensor reports `off`, and the effective target temperature becomes 17 °C while the effective preset remains `comfort`

#### Scenario: Presence cannot be determined
- **GIVEN** a thermostat with presence detection configured for two people
- **AND** neither person reports `home`
- **WHEN** one person's state is `unavailable` and the other reports `not_home`
- **THEN** the aggregate state is `Unknown`, the presence binary sensor reports `unknown`, and away temperatures are not substituted

#### Scenario: An Away template does not make an Unknown entity list Home
- **GIVEN** a thermostat with a configured entity list and template
- **AND** no entity in the list reports presence and at least one list entity is `unknown` or `unavailable`
- **WHEN** the template state is `Away`
- **THEN** the aggregate state is `Unknown`, the presence binary sensor reports `unknown`, and away temperatures are not substituted

#### Scenario: Template reports Home despite an Unknown entity-list state
- **GIVEN** a thermostat with a configured entity list and template
- **AND** the entity-list state is `Unknown`
- **WHEN** the template state is `Home`
- **THEN** the aggregate state is `Home` and the presence binary sensor reports `on`

#### Scenario: Template is the only configured source
- **GIVEN** a thermostat with presence detection configured and an empty entity list
- **AND** the template state is `Away`
- **WHEN** the template dependency changes
- **THEN** the aggregate state is `Away` and away temperatures are selected for eligible presets

#### Scenario: Template contains a complete gated condition
- **GIVEN** a thermostat with an empty entity list and a template representing `detection on AND (person A home OR person B home)`
- **WHEN** the template evaluates to false
- **THEN** the aggregate state is `Away`
- **AND** the template result is not combined with an implicit entity-list condition

#### Scenario: Presence state forced via service
- **GIVEN** an unlocked thermostat with presence detection configured
- **WHEN** `versatile_thermostat.set_presence` is called with `presence: "off"`
- **THEN** the thermostat switches to `Away` and immediately triggers forced heating or cooling control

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
