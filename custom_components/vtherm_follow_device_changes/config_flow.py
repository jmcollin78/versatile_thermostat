"""Config flow of the follow-device-changes plugin.

Two entry shapes share one integration, and the flow has a single entry point:

* the **global** entry — created by :meth:`~FollowDeviceChangesConfigFlow.async_step_user`
  when the installation has none, with the built-in default values. Its unique id is the
  domain itself, a fixed installation-wide identifier, so a second global instance is refused
  and a rename cannot orphan it. The flow ends there: no thermostat is known yet, and the
  global entry holds values edited afterwards from the options;
* the **dedicated** entry — ``async_step_thermostat``, one entry per thermostat, selected
  through a climate entity selector filtered on the thermostat integration. The selector is a
  UI hint only: the flow refuses a thermostat the policy cannot drive (a thermostat over a
  switch or over a valve) whatever way the target was submitted. A dedicated entry is only
  created once the global entry exists, because it is seeded from it.

There is no menu. The one this flow used to show asked a question with one answer: on a bare
installation "add the default settings" ended the flow immediately, so the only real choice was
the thermostat branch. Creating the entry and continuing in the same run was rejected: a
``create_entry`` result is the flow's exit, and continuing past it would mean creating the entry
imperatively and duplicating what the flow manager does with that result.

Every form is built from :data:`const.CONFIG_FIELDS`, never from a hand-written
list of keys, so the bounds, steps, units and order a user sees are exactly the
ones :func:`config_store.validate_values` enforces. The options form of an
existing entry uses the same builder, which is what makes the form and the
validator impossible to drift apart.

The entry **data** is the single source of a stored value. The options flow
therefore writes into ``data`` (and clears the obsolete ``options`` mapping)
instead of letting Home Assistant park the submitted values in ``options``,
where the resolution would ignore them by design.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.climate.const import DOMAIN as CLIMATE_DOMAIN
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from . import config_store, registry
from .const import (
    CONF_TARGET_ENTITY,
    CONF_THERMOSTAT_TYPE,
    CONFIG_FIELDS,
    DEFAULT_OPTIONS,
    DEDICATED_UNIQUE_ID_PREFIX,
    DOMAIN,
    GLOBAL_ENTRY_TITLE,
    GLOBAL_ENTRY_UNIQUE_ID,
    KIND_BOOLEAN,
    THERMOSTAT_TYPE_CLIMATE,
    THERMOSTAT_TYPE_UNKNOWN,
    VT_DOMAIN,
)

#: Error raised at the target field when the entity is not a thermostat of the
#: thermostat integration.
ERROR_NOT_A_THERMOSTAT = "not_a_thermostat"

#: Error raised at the target field when the thermostat is of a type the policy
#: cannot drive — a thermostat over a switch or over a valve.
ERROR_UNSUPPORTED_THERMOSTAT_TYPE = "unsupported_thermostat_type"

#: Error raised at the target field when the entity no longer exists.
ERROR_INVALID_ENTITY = "invalid_entity"

#: Step id of the form selecting the thermostat of a dedicated entry.
STEP_THERMOSTAT = "thermostat"


# ---------------------------------------------------------------------------
# Schema builders, driven by the declared table
# ---------------------------------------------------------------------------


def field_selector(field: Any) -> Any:
    """Return the Home Assistant selector drawing one declared field.

    The selector is built from the declaration, not from a form-local copy: its
    bounds, step and unit *are* ``field.min``, ``field.max``, ``field.step`` and
    ``field.unit``. Changing the table therefore changes the form, which is what
    task 2.4 asserts.
    """
    if field.kind == KIND_BOOLEAN:
        return selector.BooleanSelector()
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=field.min,
            max=field.max,
            step=field.step,
            unit_of_measurement=field.unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def build_options_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Build the settings schema, in declaration order.

    The keys, order, bounds, steps and units all come from
    :data:`const.CONFIG_FIELDS`; ``defaults`` only supplies the initial value of
    each field, completed by the built-in default.
    """
    return vol.Schema(
        {
            vol.Optional(
                field.key,
                default=defaults.get(field.key, DEFAULT_OPTIONS[field.key]),
            ): field_selector(field)
            for field in CONFIG_FIELDS
        }
    )


def build_target_schema() -> vol.Schema:
    """Build the thermostat selector schema.

    The selector offers climate entities of the thermostat integration only.
    The flow still validates the submitted entity: a selector is a UI hint, not
    an authorization, and a service call can submit anything.
    """
    return vol.Schema(
        {
            vol.Required(CONF_TARGET_ENTITY): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=CLIMATE_DOMAIN,
                    integration=VT_DOMAIN,
                )
            )
        }
    )


# ---------------------------------------------------------------------------
# Config flow
# ---------------------------------------------------------------------------


class FollowDeviceChangesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the global entry, or one dedicated entry per thermostat."""

    VERSION = 1

    def is_matching(self, other_flow: "ConfigFlow") -> bool:
        """Return whether another flow targets the same entry.

        Home Assistant calls this to merge flows started from different sources
        for the same unique id. A flow still on its entry point has no unique id
        yet; comparing two of those would report every pair as a match, so an
        unassigned id never matches anything.
        """
        return self.unique_id is not None and other_flow.unique_id == self.unique_id

    # -- entry point --------------------------------------------------------

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Create the global entry when missing, then configure a thermostat.

        The global entry is the baseline: a dedicated entry is seeded from it, so the flow
        creates it before offering the thermostat form. Creating it is the flow's answer, not
        something it asks about — the entry carries the built-in values and is edited afterwards
        from the integration's options.

        The flow ends once the global entry is created rather than continuing to the thermostat
        form: ``async_create_entry`` is the flow's exit, and continuing past it would mean
        creating the entry imperatively and duplicating what the flow manager already does with
        a ``create_entry`` result.
        """
        if config_store.get_global_entry(self.hass) is None:
            return await self._async_create_global_entry()
        return await self.async_step_thermostat(user_input)

    async def _async_create_global_entry(self) -> dict[str, Any]:
        """Create the global entry with the built-in values, ending the flow.

        The existence of the entry is checked *and* the unique id is registered, so the refusal
        of a second global instance does not depend on which of the two guards Home Assistant
        applies first.
        """
        await self.async_set_unique_id(GLOBAL_ENTRY_UNIQUE_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=GLOBAL_ENTRY_TITLE,
            data=config_store.build_entry_data(DEFAULT_OPTIONS),
        )

    # -- dedicated branch ---------------------------------------------------

    async def async_step_thermostat(
        self, user_input: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Create the dedicated entry of one thermostat.

        The entry is seeded with the effective values in force for that
        thermostat: creating an override must not change behaviour before the
        user edits a value.

        The global entry is a precondition, not a fallback: the dedicated entry
        is seeded from it, so the flow creates it when it is missing instead of
        seeding from values no entry holds. The entry point already guarantees
        this; the guard here keeps the requirement true for a caller that
        reaches the step directly.

        The submitted thermostat must be one the policy can drive. The selector
        already narrows the list to climate entities of the thermostat
        integration, but it is a UI hint: a service call can submit any entity,
        so the type is checked here, against the thermostat's own config entry.
        """
        if config_store.get_global_entry(self.hass) is None:
            return await self._async_create_global_entry()

        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            entity_id = user_input.get(CONF_TARGET_ENTITY)
            registry_entry = (
                er.async_get(self.hass).async_get(entity_id)
                if isinstance(entity_id, str)
                else None
            )
            thermostat_type = (
                registry.declared_type(self.hass, registry_entry.unique_id)
                if registry_entry is not None and registry_entry.unique_id
                else None
            )

            if registry_entry is None or not registry_entry.unique_id:
                errors[CONF_TARGET_ENTITY] = ERROR_INVALID_ENTITY
            elif not self._is_thermostat(registry_entry):
                errors[CONF_TARGET_ENTITY] = ERROR_NOT_A_THERMOSTAT
            elif thermostat_type != THERMOSTAT_TYPE_CLIMATE:
                errors[CONF_TARGET_ENTITY] = ERROR_UNSUPPORTED_THERMOSTAT_TYPE
                placeholders[CONF_THERMOSTAT_TYPE] = (
                    thermostat_type or THERMOSTAT_TYPE_UNKNOWN
                )
            elif (
                config_store.get_dedicated_entry(self.hass, registry_entry.unique_id)
                is not None
            ):
                return self.async_abort(reason="already_configured")
            else:
                return await self._async_create_dedicated(entity_id, registry_entry)

        return self.async_show_form(
            step_id=STEP_THERMOSTAT,
            data_schema=build_target_schema(),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def _async_create_dedicated(
        self, entity_id: str, registry_entry: Any
    ) -> dict[str, Any]:
        """Register the unique id, then create the seeded entry."""
        seed = config_store.make_dedicated_entry(
            self.hass, registry_entry.unique_id, self._thermostat_name(entity_id)
        )
        await self.async_set_unique_id(seed.unique_id)
        self._abort_if_unique_id_configured()

        return self.async_create_entry(title=seed.title, data=seed.data)

    # -- reconfigure --------------------------------------------------------

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Edit an existing entry, preserving its target thermostat.

        The target is never a form field here: it is what the entry *is*. It is
        carried over from the stored data, so submitting the form can only
        replace the values, never re-point the entry at another thermostat.
        """
        entry = self._reconfigure_entry()
        if entry is None:
            return self.async_abort(reason="unknown_entry")

        if user_input is not None:
            errors = config_store.validate_values(user_input)
            if errors:
                return self.async_show_form(
                    step_id="reconfigure",
                    data_schema=build_options_schema({**user_input}),
                    errors=errors,
                )
            config_store.apply_values(self.hass, entry, user_input)
            return self.async_abort(reason="reconfigure_successful")

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=build_options_schema(config_store.entry_values(entry)),
        )

    # -- helpers ------------------------------------------------------------

    @staticmethod
    def _is_thermostat(registry_entry: Any) -> bool:
        """Return whether a registry entry is a thermostat of the integration.

        Both facts are checked: the entity must be a climate entity, and it must
        be provided by the thermostat integration. A climate entity of another
        integration has no follow policy to configure.
        """
        return (
            getattr(registry_entry, "domain", None) == CLIMATE_DOMAIN
            and getattr(registry_entry, "platform", None) == VT_DOMAIN
        )

    def _thermostat_name(self, entity_id: str) -> str:
        """Return the display name of a thermostat, falling back to its id."""
        state = self.hass.states.get(entity_id)
        name = getattr(state, "name", None) if state is not None else None
        return name or entity_id

    def _reconfigure_entry(self) -> ConfigEntry | None:
        """Return the entry this reconfigure flow edits.

        Home Assistant starts a reconfigure flow with the entry id in its
        context; reading it there keeps the flow independent of the internal
        attribute the core stores it in.
        """
        entry_id = self.context.get("entry_id")
        if entry_id is None:
            return None
        return self.hass.config_entries.async_get_entry(entry_id)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "OptionsFlow":
        """Return the options flow of an entry."""
        return FollowDeviceChangesOptionsFlow(config_entry)


# ---------------------------------------------------------------------------
# Options flow
# ---------------------------------------------------------------------------


class FollowDeviceChangesOptionsFlow(OptionsFlow):
    """Edit the values of an existing entry, from the same declaration.

    The form is the one :func:`build_options_schema` builds, so its bounds, step,
    unit and order cannot drift from the validator.

    The submitted values are written into the entry **data**, which is the only
    source the resolution reads, and the obsolete ``options`` mapping is cleared.
    The flow result therefore carries an empty payload: letting Home Assistant
    store the values in ``options`` would make this form silently ineffective.
    """

    def __init__(self, config_entry: ConfigEntry | None = None) -> None:
        # Home Assistant constructs the options flow through
        # ``async_get_options_flow(entry)`` but assigns ``hass`` and ``handler``
        # afterwards, so the entry may legitimately be absent at this point; see
        # :meth:`_entry`.
        self._entry = config_entry

    @property
    def _config_entry(self) -> ConfigEntry:
        """Return the entry being edited, whenever it was attached."""
        if self._entry is not None:
            return self._entry
        return self.hass.config_entries.async_get_known_entry(self.handler)

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Edit the settings of the entry."""
        entry = self._config_entry

        if user_input is not None:
            errors = config_store.validate_values(user_input)
            if errors:
                return self.async_show_form(
                    step_id="init",
                    data_schema=build_options_schema({**user_input}),
                    errors=errors,
                )
            config_store.apply_values(self.hass, entry, user_input)
            return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="init",
            data_schema=build_options_schema(config_store.entry_values(entry)),
        )
