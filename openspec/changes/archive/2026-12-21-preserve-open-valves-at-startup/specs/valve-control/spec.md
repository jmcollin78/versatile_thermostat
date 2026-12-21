## ADDED Requirements

### Requirement: Valve position while startup demand is pending
On startup or entry reload, an `over_valve` thermostat resuming heating SHALL preserve each open valve's reported position until demand is known. Explicit OFF and protective stops SHALL still take effect immediately.

#### Scenario: First target matches the reported opening
- **GIVEN** a valve reporting 100% while demand is pending
- **WHEN** the first calculated target is 100%
- **THEN** the thermostat sends no valve command during initialization or the first control cycle

#### Scenario: First target differs from the reported opening
- **GIVEN** a valve reporting 50% with a 3% opening threshold and a 0–100% opening range
- **WHEN** the first calculated demand is 50%
- **THEN** the thermostat sends a single command for the mapped opening of 48%

#### Scenario: First demand is zero
- **GIVEN** a valve reporting 2% with a 3% opening threshold and a 0% closing floor
- **WHEN** the first calculated demand is zero
- **THEN** the thermostat sends a single 0% command as soon as demand is known

#### Scenario: The valve becomes available after the first calculation
- **GIVEN** a thermostat with a calculated target of 60%
- **WHEN** the valve first reports an opening of 35%
- **THEN** the first control cycle sends a single 60% command without an intermediate close

#### Scenario: Thermostat switched off while demand is pending
- **GIVEN** an open valve with a 40% closing floor
- **WHEN** the thermostat is explicitly switched off before the first calculation
- **THEN** the thermostat commands 40% immediately
