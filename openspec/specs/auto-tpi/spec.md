# Auto TPI

## Purpose

Defines automatic learning of TPI indoor (`Kint`) and outdoor (`Kext`) coefficients across control cycles, learning eligibility guards, continuous Kext tracking, persistent storage with reload-free config write-back, service controls, and legacy relearn migration notices.

## Requirements

### Requirement: Cycle eligibility and timing guards
Auto TPI SHALL evaluate learning only at the end of completed control cycles within duration tolerance (`max(0.1 * cycle_min, 1.0)` minutes), rejecting cycles interrupted by overpowering, heating failure, inactive central boiler during the on phase, or power outside `(0%, 100%)`.

#### Scenario: Cycle rejected when central boiler was off during on phase
- **GIVEN** an Auto TPI thermostat participating in central boiler control where the boiler did not run during the cycle's on phase
- **WHEN** the cycle completes
- **THEN** Auto TPI skips both `Kint` and `Kext` updates for that cycle

#### Scenario: Cycle rejected during external heating failure or overpowering
- **GIVEN** an Auto TPI thermostat where an external heating-failure manager reports a failure or overpowering occurred during the cycle
- **WHEN** the cycle completes
- **THEN** Auto TPI skips learning for that cycle

#### Scenario: Short cycle ignored without penalty
- **WHEN** a cycle finishes earlier than `cycle_min - max(0.1 * cycle_min, 1.0)` minutes
- **THEN** Auto TPI ignores the cycle without counting a learning gap

### Requirement: Kint learning from heating windows and setpoint approach
While an Auto TPI learning session is active, Auto TPI SHALL update `Kint` using a weighted geometric mean of bounded (`[0.5, 2.0]`) rise-rate ratios over multi-cycle heating windows (starting after `T_cl / 2` with gap at least 0.3 °C), and SHALL also lower `Kint` via setpoint-approach estimation when the setpoint is reached without an eligible window and the estimated `Kint` is below the current value.

#### Scenario: Heating window updates Kint within bounds
- **GIVEN** an active Auto TPI session where a multi-cycle heating window opens after `T_cl / 2` with room temperature at least 0.3 °C below target and completes with valid unsaturated cycles
- **WHEN** the window closes
- **THEN** `Kint` is updated by the weighted geometric mean of the bounded ratio and clamped to `[0.01, 3.0]`

#### Scenario: Setpoint approach lowers overly high Kint
- **GIVEN** an active Auto TPI session where the room reaches within 0.3 °C of the setpoint after at least 20 minutes and 0.3 °C of rise with no `Kint` window learned since the setpoint change
- **WHEN** the estimated `Kint` from mean power minus outdoor loss is strictly lower than current `Kint`
- **THEN** Auto TPI incorporates that lower estimate into the `Kint` average to reduce overshoot

#### Scenario: Saturated cycle closes window without resetting hold timer
- **GIVEN** an open `Kint` learning window during an active session
- **WHEN** a cycle completes at 100% power saturation
- **THEN** the current window closes without learning and without resetting the `T_cl / 2` wait timer

### Requirement: Kext session learning and session completion
Once settled (`>= 3 * T_cl` after setpoint change and setpoint reached or `>= 12 * T_cl`) with indoor-outdoor delta at least 1.0 °C, Auto TPI SHALL update `Kext` via a weighted average (clamped to `<= 1.2`) and SHALL complete the session once at least 15 `Kint` windows with stable trend (`|trend| < 5`) and 50 `Kext` samples are gathered, writing rounded coefficients to the config entry without reload and creating a persistent notification.

#### Scenario: Session completes and persists learned coefficients without reload
- **GIVEN** an active Auto TPI session that reaches 15 `Kint` windows with stable trend and 50 `Kext` samples
- **WHEN** completion is evaluated after a cycle
- **THEN** learning stops, the learned `Kint` and `Kext` rounded to 3 decimals are persisted to the config entry without reloading the thermostat, regulation immediately applies them, and a persistent notification is created when values changed significantly

#### Scenario: Anomalous overheating with negligible power ignored for Kext
- **GIVEN** a settled heating cycle with room temperature above target while cycle power is below 1%
- **WHEN** `Kext` learning evaluates the cycle
- **THEN** the cycle is rejected as anomalous overheating and `Kext` is not updated

### Requirement: Continuous Kext learning outside sessions
When `auto_tpi_continuous_kext` is enabled and at least one prior `Kext` sample exists for the active mode, Auto TPI SHALL continue adapting `Kext` outside active sessions using an exponential moving average (`0.96 * Kext + 0.04 * target`) under the same eligibility and settling guards, persisting updates without reload once deviation exceeds `0.001`.

#### Scenario: Continuous Kext adapts to seasonal drift
- **GIVEN** an Auto TPI thermostat with `auto_tpi_continuous_kext` enabled, no active session, and prior `Kext` samples
- **WHEN** eligible settled cycles shift `Kext` by more than `0.001` from the configured value
- **THEN** the updated `Kext` is applied to regulation and written to the config entry without reloading

### Requirement: Auto TPI service control and event emission
The `set_auto_tpi_mode` service SHALL start (optionally resetting learning data, default true, and detaching from central TPI configuration without reload) or stop an Auto TPI learning session, emit `versatile_thermostat_auto_tpi_event`, and reject calls when the thermostat does not use TPI or does not have Auto TPI enabled in configuration.

#### Scenario: Starting Auto TPI detaches from central TPI configuration
- **GIVEN** a TPI thermostat with Auto TPI enabled in configuration and `use_tpi_central_config` active
- **WHEN** `set_auto_tpi_mode` is called with `auto_tpi_mode: true`
- **THEN** learning starts, `use_tpi_central_config` is set to `false` without reloading the entry, and `versatile_thermostat_auto_tpi_event` is fired

#### Scenario: Calling set_auto_tpi_mode when feature disabled raises error
- **GIVEN** a TPI thermostat where `auto_tpi_mode` is disabled in configuration
- **WHEN** `set_auto_tpi_mode` is called
- **THEN** the service raises a validation error

### Requirement: Persistence and legacy relearn repair issue
Auto TPI SHALL persist learning state in Home Assistant storage across restarts, align inactive stored values with manual config changes, remove obsolete `auto_tpi_kint_too_high` repair issues on load, and raise an `auto_tpi_relearn` warning repair issue when loaded state originates from the legacy learning method until a fresh session starts from `Kint = 0.6`.

#### Scenario: Legacy stored Auto TPI state raises relearn repair issue
- **GIVEN** stored Auto TPI data from the previous learning method with prior indoor learning cycles
- **WHEN** the thermostat loads Auto TPI data on startup
- **THEN** a persistent warning repair issue `auto_tpi_relearn` is created
- **AND** starting the next Auto TPI session resets counters from `Kint = 0.6` and deletes the repair issue
