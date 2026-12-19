# Spec Delta

## ADDED Requirements

### Requirement: Desired preset preserved for the whole duration of a timed preset
While a timed preset or a manual override is active, the thermostat SHALL keep the desired preset of the thermostat unchanged and SHALL let the active timed preset determine the effective preset only. The desired preset is the preset exposed as requested by the user, i.e. the one reported in the `requested_state` section of the thermostat attributes.

#### Scenario: Effective preset is the timed preset while the desired preset is untouched
- **GIVEN** a thermostat whose desired preset is `eco`
- **WHEN** `set_timed_preset` applies `comfort` for 30 minutes
- **THEN** the effective preset is `comfort`, the requested preset remains `eco`, and only the effective preset reflects the timed preset

#### Scenario: Manual override preserves the desired preset
- **GIVEN** a thermostat whose desired preset is `comfort` and that runs a 60-minute timed `boost` preset with `manual_override_duration_min` set to 15
- **WHEN** a manual target temperature change starts the manual override
- **THEN** the effective preset becomes `none` while the requested preset remains `comfort`

### Requirement: Preset applied at the end of a timed preset
At the end of a timed preset, by expiry or through `cancel_timed_preset`, the thermostat SHALL apply the desired preset in force at that moment and SHALL NOT apply a copy of the preset that was selected before the timed preset started. No snapshot of the pre-timer preset SHALL be used as the restoration target.

#### Scenario: No selection during the timer re-applies the unchanged desired preset
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a timed `comfort` preset
- **WHEN** nothing changes the desired preset during the timer, and the timer expires
- **THEN** `eco` is applied, and it is applied because `eco` is still the desired preset, not because it was recorded before the timer

#### Scenario: Expiry applies the desired preset in force at that moment
- **GIVEN** a thermostat whose desired preset changed from `eco` to `comfort` after a timed `boost` started
- **WHEN** the timed `boost` preset expires
- **THEN** the thermostat applies `comfort` and the reported `requested_state` preset is `comfort`

#### Scenario: Cancellation applies the desired preset in force at that moment
- **GIVEN** a thermostat whose desired preset changed from `eco` to `comfort` after a timed `boost` started
- **WHEN** `cancel_timed_preset` is called before the expiry
- **THEN** the thermostat applies `comfort` immediately and emits an `end` event with `cause: "cancelled"`

#### Scenario: A preset held before the timed preset started is not re-applied
- **GIVEN** a thermostat whose desired preset was `eco` when a timed `comfort` preset started and was then changed to `boost`
- **WHEN** the timed `comfort` preset ends or is cancelled
- **THEN** `eco` is never re-applied and the thermostat stays on `boost`

#### Scenario: Event and attribute fields report the preset actually applied
- **GIVEN** a timed preset that ends after the desired preset was changed during the timer
- **WHEN** the `end` event is emitted
- **THEN** every event field or exposed attribute describing the preset applied at the end reports that desired preset and never a preset captured before the timed preset started

#### Scenario: Manual temperature change sets the desired preset that applies at the end
- **GIVEN** a thermostat whose desired preset is `eco`, `manual_override_duration_min` set to `0`, and a running timed `comfort` preset
- **WHEN** the user changes the target temperature during the timer, then the timer expires
- **THEN** the thermostat applies the preset requested by that manual change (`none`) and does not return to `eco`

### Requirement: Preset selected during a timed preset survives its end
A preset selected through `climate.set_preset_mode` while a timed preset is active SHALL become the desired preset and SHALL be applied when the timed preset ends, whether it expires or is cancelled. The timed preset keeps the effective preset until its end, so the selection is reported as the desired preset meanwhile and applied afterwards.

#### Scenario: Selection made during a timed preset is applied at expiry
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a 30-minute timed `comfort` preset
- **WHEN** the user selects `boost` while the timer runs, then the timer expires
- **THEN** the thermostat applies `boost`, reports `boost` as the `requested_state` preset, and the `end` event has `cause: "expired"`

#### Scenario: Selection made during a timed preset is applied on cancellation
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a 30-minute timed `comfort` preset
- **WHEN** the user selects `boost` while the timer runs, then `cancel_timed_preset` is called
- **THEN** the thermostat applies `boost` and emits an `end` event with `cause: "cancelled"`

#### Scenario: Selection equal to the timed preset is honoured
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a timed `comfort` preset
- **WHEN** the user selects `comfort` while the timer runs, then the timer expires
- **THEN** the thermostat stays on `comfort` and the desired preset is `comfort`, without any reversion to `eco`

### Requirement: Repeated timed preset start keeps the desired preset as the end target
A second `set_timed_preset` call during an active timed preset SHALL replace the forced preset and its end time without changing the desired preset, so the preset applied at the end remains the desired preset in force at that moment.

#### Scenario: Repeated start does not resurrect the pre-timer preset
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a 60-minute timed `boost` preset
- **WHEN** `set_timed_preset` is called with `preset: "comfort"` and `duration_minutes: 30`, then the timer expires
- **THEN** the thermostat applies `eco`, not `boost`

#### Scenario: Repeated start keeps a selection made during the timer
- **GIVEN** a thermostat whose desired preset is `eco`, that runs a 60-minute timed `boost` preset and whose desired preset became `comfort` through a selection during the timer
- **WHEN** `set_timed_preset` is called again with `preset: "boost"`, then the timer expires
- **THEN** the thermostat applies `comfort`, not `eco` and not `boost`

### Requirement: Requested HVAC mode change survives the end of a timed preset
A requested HVAC mode change made while a timed preset is active SHALL be preserved when the timed preset ends; the end of the timed preset SHALL affect the preset only. A preset selected during the timer does not revert the requested HVAC mode either.

#### Scenario: HVAC mode changed during a timed preset is kept after expiry
- **GIVEN** a thermostat requested to heat with desired preset `eco` and running a timed `comfort` preset
- **WHEN** the user requests the `cool` mode during the timer, then the timer expires
- **THEN** the thermostat remains requested to cool and applies the desired preset `eco`

#### Scenario: HVAC mode and preset both changed during the timer are both kept
- **GIVEN** a thermostat requested to heat with desired preset `eco` and running a timed `comfort` preset
- **WHEN** the user requests the `cool` mode and selects `boost` during the timer, then the timer expires
- **THEN** the thermostat remains requested to cool and applies `boost`

### Requirement: External demand ends a timed preset without restoring a preset
When an external demand ends an active timed preset, the thermostat SHALL end it with `cause: "external_demand"`, apply the preset requested by that demand (`none` for a manual gesture), and SHALL NOT re-apply any preset held before the timed preset started.

#### Scenario: External demand ends the timer and the demand preset applies
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a timed `comfort` preset
- **WHEN** an external demand reporting a manual target temperature gesture ends the timed preset
- **THEN** the `end` event has `cause: "external_demand"` and the thermostat applies `none`, without applying `eco` afterwards

## MODIFIED Requirements

### Requirement: Timed preset application and cancellation
The `set_timed_preset` service SHALL validate that `preset` is supported and `duration_minutes` is strictly positive, apply the timed preset until expiry without overwriting the desired preset, emit `versatile_thermostat_timed_preset_event` on start and end, and apply the desired preset in force at the end, on expiry and on `cancel_timed_preset` alike. The scenario names that mention a "previous" or "original" preset designate that desired preset, never a snapshot taken before the timed preset started.

#### Scenario: Timed boost preset expires and restores previous preset
- **GIVEN** a thermostat whose desired preset is `eco`
- **WHEN** `set_timed_preset` is called with `preset: "boost"` and `duration_minutes: 30`
- **THEN** the thermostat switches to `boost`, emits a `start` timed-preset event, and after 30 minutes applies the desired preset `eco` and emits an `end` event with `cause: "expired"`

#### Scenario: Cancelling a timed preset restores original preset immediately
- **GIVEN** a thermostat with desired preset `comfort` running a timed `boost` preset
- **WHEN** `cancel_timed_preset` is called before expiry
- **THEN** the timer is cancelled, the desired preset `comfort` is applied immediately, and an `end` event with `cause: "cancelled"` is emitted

#### Scenario: Invalid timed preset or non-positive duration rejected
- **WHEN** `set_timed_preset` is called with an unsupported preset name or `duration_minutes <= 0`
- **THEN** the service raises a validation error

#### Scenario: Timed preset set while the effective HVAC mode is off still applies later
- **GIVEN** a thermostat whose effective HVAC mode is forced to `off` by external auto-start/stop and whose desired preset is `eco`
- **WHEN** a 30-minute timed `comfort` preset is set during that period and the effective HVAC mode stops being `off` 10 minutes later
- **THEN** the thermostat applies `comfort` for the remaining 20 minutes, then applies the desired preset `eco` at its end, without a new `set_timed_preset` call

#### Scenario: No selection during the timer reapplies the unchanged desired preset
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a timed `comfort` preset
- **WHEN** nothing changes the desired preset during the timer, and the timer expires
- **THEN** `eco` is applied because it is still the desired preset, not because it was recorded before the timer

#### Scenario: Expiry applies the desired preset in force at that moment
- **GIVEN** a thermostat whose desired preset changed from `eco` to `comfort` after a timed `boost` started
- **WHEN** the timed `boost` preset expires
- **THEN** the thermostat applies `comfort` and reports `comfort` as the requested preset

#### Scenario: Cancellation applies the desired preset in force at that moment
- **GIVEN** a thermostat whose desired preset changed from `eco` to `comfort` after a timed `boost` started
- **WHEN** `cancel_timed_preset` is called before expiry
- **THEN** the thermostat applies `comfort` immediately and emits an `end` event with `cause: "cancelled"`

#### Scenario: A preset held before the timed preset started is not reapplied
- **GIVEN** a thermostat whose desired preset was `eco` when a timed `comfort` preset started and was then changed to `boost`
- **WHEN** the timed `comfort` preset ends or is cancelled
- **THEN** `eco` is never reapplied and the thermostat stays on `boost`

#### Scenario: Event and attribute fields report the preset applied at the end
- **GIVEN** a timed preset that ends after the desired preset was changed during the timer
- **WHEN** the `end` event is emitted
- **THEN** every event field or exposed attribute describing the preset applied at the end reports that desired preset and never a preset captured before the timed preset started

#### Scenario: Manual temperature change sets the desired preset that applies at the end
- **GIVEN** a thermostat whose desired preset is `eco`, `manual_override_duration_min` set to `0`, and a running timed `comfort` preset
- **WHEN** the user changes the target temperature during the timer, then the timer expires
- **THEN** the thermostat applies the preset requested by that manual change (`none`) and does not return to `eco`

#### Scenario: Selection made during a timed preset is applied at expiry
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a 30-minute timed `comfort` preset
- **WHEN** the user selects `boost` while the timer runs, then the timer expires
- **THEN** the thermostat applies `boost`, reports `boost` as the requested preset, and the `end` event has `cause: "expired"`

#### Scenario: Selection made during a timed preset is applied on cancellation
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a 30-minute timed `comfort` preset
- **WHEN** the user selects `boost` while the timer runs, then `cancel_timed_preset` is called
- **THEN** the thermostat applies `boost` and emits an `end` event with `cause: "cancelled"`

#### Scenario: Selection equal to the timed preset is honoured
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a timed `comfort` preset
- **WHEN** the user selects `comfort` while the timer runs, then the timer expires
- **THEN** the thermostat stays on `comfort` and the desired preset is `comfort`, without reapplying `eco`

#### Scenario: Repeated start does not resurrect the pre-timer preset
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a 60-minute timed `boost` preset
- **WHEN** `set_timed_preset` is called with `preset: "comfort"` and `duration_minutes: 30`, then the timer expires
- **THEN** the thermostat applies `eco`, not `boost`

#### Scenario: Repeated start keeps a selection made during the timer
- **GIVEN** a thermostat whose desired preset is `eco`, that runs a 60-minute timed `boost` preset, and whose desired preset became `comfort` during the timer
- **WHEN** `set_timed_preset` is called again with `preset: "boost"`, then the timer expires
- **THEN** the thermostat applies `comfort`, not `eco` or `boost`

#### Scenario: HVAC mode changed during a timed preset is kept after expiry
- **GIVEN** a thermostat requested to heat with desired preset `eco` and running a timed `comfort` preset
- **WHEN** the user requests the `cool` mode during the timer, then the timer expires
- **THEN** the thermostat remains requested to cool and applies the desired preset `eco`

#### Scenario: HVAC mode and preset both changed during the timer are both kept
- **GIVEN** a thermostat requested to heat with desired preset `eco` and running a timed `comfort` preset
- **WHEN** the user requests the `cool` mode and selects `boost` during the timer, then the timer expires
- **THEN** the thermostat remains requested to cool and applies `boost`

#### Scenario: External demand ends the timer and the demand preset applies
- **GIVEN** a thermostat whose desired preset is `eco` and that runs a timed `comfort` preset
- **WHEN** an external demand reporting a manual target temperature gesture ends the timer
- **THEN** the `end` event has `cause: "external_demand"` and the thermostat applies `none`, without reapplying `eco` afterwards

### Requirement: Manual override duration and resumption of interrupted timed presets
When `manual_override_duration_min` is positive and a manual temperature change occurs while a non-`none` preset or timed preset is active, the thermostat SHALL start a manual override (`none` preset) for `manual_override_duration_min` minutes, extend the timer on subsequent manual changes, resume an interrupted regular timed preset if still unexpired upon expiry, cancel without reverting if the user selects a preset, and apply the desired preset when the override or the resumed timed preset ends.

#### Scenario: Manual temperature change interrupts and later resumes a timed preset
- **GIVEN** a thermostat with `manual_override_duration_min=15` currently in a 60-minute timed `boost` preset (45 minutes remaining)
- **WHEN** the user sets a manual target temperature and 15 minutes pass
- **THEN** the thermostat applies the manual temperature for 15 minutes and then resumes the timed `boost` preset for its remaining 30 minutes

#### Scenario: Manual override preserves the desired preset
- **GIVEN** a thermostat whose desired preset is `comfort` and that runs a 60-minute timed `boost` preset with `manual_override_duration_min` set to 15
- **WHEN** a manual target temperature change starts the manual override
- **THEN** the effective preset becomes `none` while the requested preset remains `comfort`

#### Scenario: Selecting a preset cancels manual override without reverting
- **GIVEN** a thermostat in an active manual override originally from `comfort`
- **WHEN** the user selects the `eco` preset
- **THEN** the manual override ends with `cause: "preset_selected"` and the thermostat stays in `eco`

#### Scenario: Resumed timed preset ends on the desired preset
- **GIVEN** a thermostat whose desired preset is `comfort` and a 60-minute timed `boost` preset interrupted by a manual override
- **WHEN** the override expires, the remaining `boost` runs to its own end and then expires
- **THEN** the thermostat applies `comfort`

#### Scenario: Selection during an override that interrupted a timed preset is final
- **GIVEN** a thermostat running a 60-minute timed `boost` preset interrupted by a manual override
- **WHEN** the user selects `eco` during the override
- **THEN** the override ends with `cause: "preset_selected"`, the interrupted timed `boost` is not resumed, and `eco` remains the effective preset

### Requirement: Persistence and restoration of timed presets
The thermostat SHALL persist active timed preset and manual override metadata across restarts, re-arm unexpired timers on startup, and apply the desired preset in force, whether the timed preset expires after the restart or had already expired while the thermostat was offline.

#### Scenario: Timed preset expired during Home Assistant restart
- **GIVEN** a thermostat that had an active timed `boost` preset with desired preset `comfort` whose end time passed while Home Assistant was stopped
- **WHEN** the thermostat restarts and completes initialization
- **THEN** the expired timed preset is cleared and `comfort` is applied

#### Scenario: Selection made during a timer survives a restart
- **GIVEN** a thermostat whose desired preset is `eco`, running a 30-minute timed `comfort` preset, whose desired preset became `boost` through a selection before Home Assistant stopped
- **WHEN** the thermostat restarts before the end time and the timer then expires
- **THEN** the timed preset is re-armed and `boost` is applied at its end

### Requirement: Bounded preset expiration holds
The thermostat SHALL allow external plugins to acquire independent opaque expiration hold tokens capped at 30 seconds without altering the end time, release all generic holds automatically on real requested-state intention changes or unload, and reconcile any overdue expiry when the final hold releases by applying the desired preset in force.

#### Scenario: Releasing final hold after expiration triggers immediate expiry
- **GIVEN** a timed preset whose expiration time passes while an external plugin holds a valid expiration hold token
- **WHEN** the plugin releases that hold token
- **THEN** the overdue timed preset expires immediately and applies the desired preset

#### Scenario: Intention change automatically releases generic holds
- **GIVEN** a timed preset with an active generic expiration hold
- **WHEN** the requested state changes preset, HVAC mode, or target temperature
- **THEN** all generic expiration holds are released automatically

#### Scenario: Selection during a hold is applied after the release
- **GIVEN** a timed `comfort` preset whose desired preset is `eco` and whose end time passed while an expiration hold is active
- **WHEN** the user selects `boost`, which releases the generic holds
- **THEN** the overdue timed preset ends and `boost` is applied
