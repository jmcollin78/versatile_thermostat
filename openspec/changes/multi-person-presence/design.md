# Design: Multiple presence sources

## Configuration

Keep the existing `presence_sensor_entity_id` config key so existing config entries, central-config discovery, and the LLM snapshot projection do not need a key migration. It accepts a scalar legacy entity ID or a list of entities in the existing `person`, `binary_sensor`, and `input_boolean` domains. Add an optional `presence_template` string. Either source can be configured alone, or both can be configured. A blank entity list or template is an unconfigured source; enabling presence requires at least one source. Include both keys in the central presence schema so inherited configuration strips local copies consistently.

## State and composition

Each configured source resolves to Home, Away, or Unknown. A non-empty entity list resolves Home if any entity is `home` or `on`, Away only if all are `not_home` or `off`, and Unknown otherwise. The template is a complete condition: a rendered boolean true or `on`/`home` means Home; false or `off`/`not_home` means Away; other results and rendering failures mean Unknown. A template cannot gate an entity list.

When both sources are configured, combine them with three-state OR: Home from either source wins, Away requires both sources Away, and all other combinations are Unknown. When only one source is configured, use its state. Only confirmed aggregate Away selects away temperatures. `is_detected` is true only for confirmed Home.

Use Home Assistant's tracked-template API to evaluate the template initially and refresh it when referenced states change. Release the template tracker through the existing manager listener cleanup. Preserve the existing entity state and entity-registry listeners and rename persistence. Template references are not rewritten when entity IDs are renamed.

Only changes in the final aggregate state request thermostat recalculation. When the aggregate is Unknown, the public presence binary sensor reports unknown; no away temperature is selected.

## Compatibility

Do not rename the persisted entity configuration key or bump the config-entry version. Preserve the existing single-ID diagnostic attribute when exactly one entity is selected and add a plural attribute for the configured list. Keep the LLM central snapshot allowlist restricted to entity IDs; never export the raw template.

## Validation

Test the full entity-list/template OR truth table, template booleans and supported state strings, unsupported values and render errors, startup rendering, dependency-triggered reevaluation, listener cleanup, missing/unavailable entity states, entity removal and rename, central and specific flows, empty-source rejection, syntax validation, legacy scalar values, public binary-sensor state, central snapshot projection, and unchanged `set_presence` and away-preset behavior.
