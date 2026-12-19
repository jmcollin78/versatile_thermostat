## ADDED Requirements

### Requirement: Central boiler decider registration
`vtherm_api` SHALL let one plugin register a central boiler decider and return the function that removes this registration. A second decider, an object that is not a decider (a class, or one whose `decide_central_boiler` is a coroutine function) and a core that does not consult a decider SHALL be refused with typed errors, leaving the registered decider in place.

#### Scenario: Second decider refused
- **GIVEN** a registered central boiler decider
- **WHEN** another plugin registers a decider
- **THEN** `CentralBoilerDeciderAlreadyRegisteredError` is raised and the first decider stays registered

#### Scenario: Remove function acts once
- **GIVEN** a decider registered and then removed with its remove function
- **WHEN** the same function is called again after another decider registered
- **THEN** the later registration is not removed

### Requirement: Central boiler decider calls from the event loop only
Registering, removing and requesting a central boiler decision SHALL be called from the Home Assistant event loop; from another thread they SHALL raise `RuntimeError` before changing anything.

#### Scenario: Request from another thread
- **GIVEN** a registered central boiler decider
- **WHEN** a plugin requests a decision from an executor thread
- **THEN** `RuntimeError` is raised, nothing is scheduled and the decider stays registered

### Requirement: Central boiler decision request
`request_central_boiler_decision` SHALL ask the core to decide again after the caller returns, and SHALL raise `CentralBoilerDeciderNotConfiguredError` when the central boiler has no activation or deactivation command or the central configuration is not loaded.

#### Scenario: Request while the central configuration is reloading
- **GIVEN** a registered decider and the central configuration unloaded
- **WHEN** the plugin requests a decision
- **THEN** `CentralBoilerDeciderNotConfiguredError` is raised and nothing is decided
