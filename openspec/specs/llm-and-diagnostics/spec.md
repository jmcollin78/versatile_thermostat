# LLM and Diagnostics

## Purpose

Defines Assist LLM tool exposure and behavior, the in-memory ring-buffer log collector with export service and signed HTTP download endpoint, and structured thermostat diagnostic attributes and state messages.

## Requirements

### Requirement: Assist LLM tool exposure rules
The integration SHALL expose its Assist LLM tools only for Home Assistant's `assist` API when at least one Versatile Thermostat climate entity is loaded and exposed to the assistant, honoring global `llm_mode`: `"all"` (default, all Assist and MCP clients), `"mcp_only"` (only `mcp_server` platform), or `"disabled"` (none).

#### Scenario: MCP-only mode hides tools from non-MCP Assist clients
- **GIVEN** `llm_mode` is set to `mcp_only` in `configuration.yaml`
- **WHEN** a non-MCP Assist client requests tools while a thermostat is exposed
- **THEN** no Versatile Thermostat LLM tools are returned
- **AND** an `mcp_server` client receives the tools

#### Scenario: No exposed thermostat entities suppresses all tools
- **GIVEN** `llm_mode` is set to `all` and no Versatile Thermostat climate entity is exposed to the assistant
- **WHEN** Assist requests tools
- **THEN** no Versatile Thermostat LLM tools are returned

### Requirement: Read-only diagnostic and history LLM tools
The integration SHALL provide read-only LLM tools to list thermostats (`list_vtherms`), fetch full state (`get_status`), produce structured diagnostics (`diagnose`), export paginated Recorder history (`get_history`, timezone-aware timestamps, max 14 days, no future end, limit `1..500`), query recent in-memory logs (`get_logs`, capped at 5000 entries), inspect known plugins (`get_plugins`), and read central configuration snapshots scoped to user permissions without exposing sensitive fields.

#### Scenario: History query rejects period exceeding 14 days or missing timezone
- **WHEN** `get_history` is called with a period longer than 14 days or naive timestamps without timezone offset
- **THEN** the tool returns a structured error (`invalid_period_max_14_days` or `timezone_required`) without querying the Recorder

#### Scenario: Non-admin central configuration snapshot restricted to inherited groups
- **GIVEN** a non-admin authenticated user with read access to an exposed thermostat
- **WHEN** `diagnose` or `get_status` builds the central configuration snapshot
- **THEN** only inherited configuration groups are included and sensitive fields such as lock codes or boiler templates are never exported

#### Scenario: Log query reports bounded results and truncation
- **GIVEN** an exposed thermostat with more than 5000 collector entries matching the requested time range and `min_level: WARNING`
- **WHEN** `get_logs` is called with valid offset-bearing timestamps and `min_level: WARNING`
- **THEN** it returns the last 5000 matching entries in collector insertion order and reports the selected, returned, and omitted counts with truncation indicated

#### Scenario: Log query defaults to the last hour and DEBUG
- **GIVEN** an exposed thermostat with collector entries from the last hour
- **WHEN** `get_logs` is called without `start_time`, `end_time`, or `min_level`
- **THEN** the query uses the current UTC time as its end, one hour earlier as its start, and `DEBUG` as the minimum level

#### Scenario: Log query rejects invalid time bounds
- **GIVEN** an exposed thermostat with an available log collector
- **WHEN** `get_logs` is called with a timestamp that has no timezone offset or with a start later than its end
- **THEN** it returns a structured parameter or period error without reading the collector

#### Scenario: Plugin query identifies incomplete discovery
- **GIVEN** a configured plugin link whose diagnostics source is unavailable or cannot be fully inspected
- **WHEN** `get_plugins` reads the thermostat's plugin information
- **THEN** the result marks discovery or diagnostics as partial and reports the relevant error instead of presenting the available information as complete

### Requirement: Control and TPI optimization LLM tools
The integration SHALL provide control LLM tools (`set_temperature`, `set_preset`, `set_hvac_mode`) and a 3-stage TPI optimization workflow (`check_tpi_optimization`, `analyze_tpi_coefficients`, `set_tpi_coefficients`), enforcing authenticated control permissions, parameter bounds, two-step token confirmation (600-second TTL) for large TPI coefficient changes (`|Δcoef_int| >= 0.15`, `|Δcoef_ext| >= 0.01`, or `>= 50%` relative change), and readback verification up to 5 seconds.

#### Scenario: Large TPI coefficient change requires confirmation token
- **GIVEN** an authenticated user with control permission on a classic TPI thermostat
- **WHEN** `set_tpi_coefficients` is called with a `coef_int` delta of `0.20` without confirmation
- **THEN** the tool does not apply the change and returns a 600-second `confirmation_token` bound to the user, entity, and values
- **AND** re-submitting with that token and `confirm_large_change: true` applies the parameters and verifies readback

### Requirement: In-memory log collector and download service
The integration SHALL capture Versatile Thermostat logs in a thread-safe ring buffer (capped at 100,000 entries and `log_buffer_max_age_hours`, default 4 hours) and expose the `download_logs` climate entity service to export filtered logs with entry config into `config/www/versatile_thermostat/`, purging files older than 24 hours and posting a persistent notification with a 24-hour signed URL.

#### Scenario: Exporting thermostat logs creates file and signed notification
- **WHEN** `versatile_thermostat.download_logs` is called on a thermostat entity with `log_level: INFO`
- **THEN** a log file named `vtherm_logs_<safe_name>_<YYYYMMDD_HHMMSS>.log` containing the config entry header and matching entries is written, files older than 24 hours are removed, and a persistent notification is created with a signed download link

#### Scenario: Log collector available after a VTherm entry reload
- **GIVEN** an instance whose only config entry is a thermostat, with no central configuration and no plugin registered
- **WHEN** that entry is reloaded
- **THEN** the existing log collector is re-attached to the reloaded entry, the records buffered before the reload remain readable, and `download_logs` and the log LLM tool keep working

#### Scenario: Download fails when the log collector is missing
- **GIVEN** a thermostat whose log collector is not available
- **WHEN** `versatile_thermostat.download_logs` is called on it
- **THEN** the service call fails with an explicit error instead of reporting success without exporting anything
- **AND** the log LLM tool reports a `collector_unavailable` error

### Requirement: Signed HTTP log download endpoint
The integration SHALL serve exported log files at `GET /api/versatile_thermostat/logs/{filename}` requiring authentication, validating strict filename format (`vtherm_logs_<name>_<YYYYMMDD>_<HHMMSS>.log`), and rejecting path traversal or missing files.

#### Scenario: Invalid log filename rejected by HTTP download endpoint
- **WHEN** a client requests `GET /api/versatile_thermostat/logs/../secrets.yaml`
- **THEN** the endpoint rejects the request with HTTP 400 (`Invalid filename`)

### Requirement: Structured custom attributes and diagnostic state messages
Each thermostat SHALL publish structured `extra_state_attributes` (`specific_states`, `configuration`, `preset_temperatures`, `current_state`, `requested_state`, and manager sections) and populate `specific_states.messages` with active alerts (`safety_detected`, `overpowering_detected`, `not_initialized`, `underlying_unavailable`), any non-null `hvac_off_reason`, and any non-null `temperature_reason`.

#### Scenario: Underlying unavailability published in state messages
- **GIVEN** an initialized thermostat whose underlying switch transitions to `unavailable`
- **WHEN** custom attributes are updated
- **THEN** `specific_states.unavailable_underlying_entities` lists that entity and `specific_states.messages` includes `underlying_unavailable`
