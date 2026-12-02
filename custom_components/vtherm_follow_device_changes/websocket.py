"""Administrator commands to read, save and change the scope of follow settings."""

from __future__ import annotations

from asyncio import Lock
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from vtherm_api.log_collector import get_vtherm_logger

from . import config_store, registry
from .config_store import EffectiveConfig
from .const import (
    ATTR_WS_APPLIED,
    ATTR_WS_ENTRY_ID,
    ATTR_WS_ERRORS,
    ATTR_WS_FIELDS,
    ATTR_WS_SAVED,
    ATTR_WS_SCOPE,
    ATTR_WS_TARGET_SCOPE,
    ATTR_WS_THERMOSTAT,
    ATTR_WS_VALUES,
    CONF_TARGET_VTHERM,
    CONFIG_FIELDS,
    DATA_CONFIG_LOCK,
    DATA_WS_REGISTERED,
    DOMAIN,
    ERR_INVALID_TARGET,
    ERR_NO_CONFIG_ENTRY,
    ERR_SCOPE_CHANGE,
    ERR_STALE_CONFIG,
    SCOPE_DEDICATED,
    SCOPE_GLOBAL,
    THERMOSTAT_TYPE_CLIMATE,
    VT_DOMAIN,
    WS_GET_CONFIG,
    WS_SAVE_CONFIG,
    WS_SET_SCOPE,
    ConfigField,
)

_LOGGER = get_vtherm_logger(__name__)

_ENTRY_ID = vol.All(str, vol.Length(min=1))
_SCOPE = vol.In((SCOPE_GLOBAL, SCOPE_DEDICATED))


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


def field_payload(field: ConfigField) -> dict[str, Any]:
    """Describe one declared field for the card, which draws it from this.

    Only what the card needs is sent: the key, the kind, and for a bounded number
    its bounds, step and unit. A card that read these from a copy of the table
    would drift the day a bound changes; reading them from here cannot.
    """
    payload: dict[str, Any] = {"key": field.key, "kind": field.kind}
    if field.numeric:
        payload["min"] = field.min
        payload["max"] = field.max
        payload["step"] = field.step
    if field.unit is not None:
        payload["unit"] = field.unit
    return payload


def config_payload(
    effective: EffectiveConfig, thermostat: str | None
) -> dict[str, Any]:
    """Build the answer shared by the read and the write commands.

    The values travel with their scope and their owning entry, so the card can
    tell the user where a value comes from without a second call.
    """
    return {
        ATTR_WS_THERMOSTAT: thermostat,
        ATTR_WS_SCOPE: effective.scope,
        ATTR_WS_ENTRY_ID: effective.entry_id,
        ATTR_WS_VALUES: dict(effective.values),
        ATTR_WS_FIELDS: [field_payload(field) for field in CONFIG_FIELDS],
    }


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_GET_CONFIG,
        vol.Optional(ATTR_WS_THERMOSTAT): _ENTRY_ID,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get_config(
    hass: HomeAssistant,
    connection: Any,
    msg: dict[str, Any],
) -> None:
    """Return the effective values of a thermostat and where they come from.

    A thermostat with no dedicated entry answers with the global values and
    ``scope: global``; an installation with no entry at all answers with the
    built-in defaults and ``scope: defaults``. The answer is never an error for a
    missing entry: a configuration is always resolvable, which is what lets the
    card show something before anything is written.
    """
    thermostat = msg.get(ATTR_WS_THERMOSTAT)
    if thermostat is not None and _thermostat(hass, connection, msg) is None:
        return
    effective = config_store.resolve_effective(hass, thermostat)
    connection.send_result(msg["id"], config_payload(effective, thermostat))


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SAVE_CONFIG,
        vol.Optional(ATTR_WS_THERMOSTAT): _ENTRY_ID,
        vol.Required(ATTR_WS_SCOPE): _SCOPE,
        vol.Required(ATTR_WS_ENTRY_ID): _ENTRY_ID,
        vol.Required(ATTR_WS_VALUES): dict,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_config(
    hass: HomeAssistant,
    connection: Any,
    msg: dict[str, Any],
) -> None:
    """Write a validated batch, reporting every faulty field at once.

    A refused batch is answered with a result carrying an ``errors`` map and
    ``saved: false``, not with an error frame: an error frame holds a single text,
    which the card could not place next to the field it belongs to. The answer also
    carries the effective state, so a card that drifted is redrawn from what the
    thermostat really uses.

    Nothing is written when any value is refused — no partial write exists, which
    is asserted by the tests on the entry's data.
    """
    async with _mutation_lock(hass):
        thermostat = msg.get(ATTR_WS_THERMOSTAT)
        if thermostat is not None and _thermostat(hass, connection, msg) is None:
            return
        writable_scope = SCOPE_GLOBAL if thermostat is None else SCOPE_DEDICATED
        effective = config_store.resolve_effective(hass, thermostat)
        if msg[ATTR_WS_SCOPE] != writable_scope:
            _stale(connection, msg)
            return
        if not _matches(connection, msg, effective):
            return
        entry = hass.config_entries.async_get_entry(msg[ATTR_WS_ENTRY_ID])
        assert entry is not None
        try:
            config_store.apply_values(hass, entry, msg[ATTR_WS_VALUES])
        except config_store.ConfigStoreError as err:
            connection.send_result(
                msg["id"],
                {
                    **config_payload(effective, thermostat),
                    ATTR_WS_ERRORS: err.errors,
                    ATTR_WS_SAVED: False,
                },
            )
            return
        applied = await config_store.async_refresh_managers(hass, entry)
        connection.send_result(
            msg["id"],
            {
                **config_payload(config_store.resolve_effective(hass, thermostat), thermostat),
                ATTR_WS_ERRORS: {},
                ATTR_WS_SAVED: True,
                ATTR_WS_APPLIED: applied,
            },
        )


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SET_SCOPE,
        vol.Required(ATTR_WS_THERMOSTAT): _ENTRY_ID,
        vol.Required(ATTR_WS_SCOPE): _SCOPE,
        vol.Required(ATTR_WS_ENTRY_ID): _ENTRY_ID,
        vol.Required(ATTR_WS_TARGET_SCOPE): _SCOPE,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_scope(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> None:
    """Create or remove the named thermostat's dedicated entry."""
    async with _mutation_lock(hass):
        vtherm = _thermostat(hass, connection, msg)
        if vtherm is None:
            return
        uid = vtherm.entry_id
        effective = config_store.resolve_effective(hass, uid)
        if not _matches(connection, msg, effective):
            return
        target_scope = msg[ATTR_WS_TARGET_SCOPE]
        if target_scope == effective.scope or config_store.get_global_entry(hass) is None:
            connection.send_error(msg["id"], ERR_SCOPE_CHANGE, "Scope change is not available")
            return

        try:
            if target_scope == SCOPE_DEDICATED:
                entry = config_store.build_dedicated_entry(hass, uid, vtherm.title)
                await hass.config_entries.async_add(entry)
                entry_ready = entry.state is ConfigEntryState.LOADED
            else:
                entry = hass.config_entries.async_get_entry(msg[ATTR_WS_ENTRY_ID])
                assert entry is not None
                result = await hass.config_entries.async_remove(entry.entry_id)
                entry_ready = not result["require_restart"]
        except (config_store.ConfigStoreError, HomeAssistantError) as err:
            _LOGGER.warning("%s - could not change scope for %s: %s", DOMAIN, uid, err)
            connection.send_error(msg["id"], ERR_SCOPE_CHANGE, "Scope change failed")
            return

        applied = await config_store.async_refresh_managers(hass, entry)
        connection.send_result(
            msg["id"],
            {
                **config_payload(config_store.resolve_effective(hass, uid), uid),
                ATTR_WS_APPLIED: applied and entry_ready,
            },
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mutation_lock(hass: HomeAssistant) -> Lock:
    return registry.domain_data(hass).setdefault(DATA_CONFIG_LOCK, Lock())


def _thermostat(hass: HomeAssistant, connection: Any, msg: dict[str, Any]) -> ConfigEntry | None:
    entry = hass.config_entries.async_get_entry(msg[ATTR_WS_THERMOSTAT])
    if (
        entry is not None
        and entry.domain == VT_DOMAIN
        and registry.thermostat_type(entry) == THERMOSTAT_TYPE_CLIMATE
    ):
        return entry
    connection.send_error(msg["id"], ERR_INVALID_TARGET, "Unknown or unsupported VTherm entry")
    return None


def _stale(connection: Any, msg: dict[str, Any]) -> None:
    connection.send_error(msg["id"], ERR_STALE_CONFIG, "Configuration ownership has changed")


def _matches(connection: Any, msg: dict[str, Any], effective: EffectiveConfig) -> bool:
    if effective.entry_id is None:
        connection.send_error(msg["id"], ERR_NO_CONFIG_ENTRY, "No configuration entry owns these values")
        return False
    if msg[ATTR_WS_SCOPE] != effective.scope or msg[ATTR_WS_ENTRY_ID] != effective.entry_id:
        _stale(connection, msg)
        return False
    return True


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands, once per running instance.

    Registration is idempotent: the shared command registry survives the unload of
    this integration, so a reload must not register the same commands again. The
    guard lives in ``hass.data`` for exactly that reason, and the commands are
    registered there with no schema so that the flag reads back as a plain fact.
    """
    data = hass.data.setdefault(DOMAIN, {})
    if data.get(DATA_WS_REGISTERED):
        return
    websocket_api.async_register_command(hass, ws_get_config)
    websocket_api.async_register_command(hass, ws_save_config)
    websocket_api.async_register_command(hass, ws_set_scope)
    data[DATA_WS_REGISTERED] = True
    _LOGGER.debug("follow device changes: WebSocket commands registered")


def targeted_thermostat(entry: Any) -> str | None:
    """Return the thermostat unique id a dedicated entry targets, if any.

    The global entry targets nothing: it holds the installation-wide defaults,
    which is why its ``data`` has no target key.
    """
    target = entry.data.get(CONF_TARGET_VTHERM)
    return target if isinstance(target, str) else None


__all__: list[str] = [
    "async_register_commands",
    "config_payload",
    "field_payload",
    "targeted_thermostat",
    "ws_get_config",
    "ws_save_config",
    "ws_set_scope",
]
