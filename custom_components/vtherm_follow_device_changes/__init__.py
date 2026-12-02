"""The VTherm follow-device-changes integration.

One integration, two entry shapes: a single **global** entry holding
installation-wide default settings, and per-thermostat **dedicated** overrides.
The integration publishes one follow switch per eligible thermostat and registers
a feature-manager factory through ``vtherm_api``; the core then instantiates one
manager per thermostat and resolves it as the follow-policy decision owner.

The switch belongs to a thermostat device, never to the global settings as an
activation control. The dedicated entry hosts it when loaded; otherwise the
global entry can supply the platform for thermostats using its defaults.

``vtherm_dashboard`` is an ``after_dependencies`` entry, never a required
dependency: the switch and the policy work without it, and its absence is not an
error. Every dashboard touch point is conditional on :func:`dashboard_available`.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryChange, SIGNAL_CONFIG_ENTRY_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from vtherm_api import VThermAPI
from vtherm_api.log_collector import get_vtherm_logger

from . import config_store, factory, registry
from .const import (
    DASHBOARD_DOMAIN,
    DASHBOARD_VERSION,
    DATA_CONFIG_SUBSCRIBED,
    DATA_RECONCILE_LOCK,
    DATA_STATIC_PATH_REGISTERED,
    DATA_UI_PLUGIN_REGISTERED,
    DOMAIN,
    PLATFORM_SWITCH,
    STATIC_URL,
    UI_BUNDLE_NAME,
    VT_DOMAIN,
    WWW_DIR,
)
from .websocket import async_register_commands

__all__ = [
    "DOMAIN",
    "CONFIG_SCHEMA",
    "MANIFEST_VERSION",
    "async_setup",
    "async_setup_entry",
    "async_unload_entry",
    "dashboard_available",
]

_LOGGER = get_vtherm_logger(__name__)

#: Platforms set up for an entry. Only the switch exists today; the value is a
#: tuple so a second platform joins it without touching the call sites.
PLATFORMS: tuple[str, ...] = (PLATFORM_SWITCH,)

#: The integration is configured exclusively through config entries: it takes no
#: ``configuration.yaml`` section. Declaring the empty schema is what Home
#: Assistant expects from an integration defining ``async_setup``.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def dashboard_available(hass: HomeAssistant) -> bool:
    """Return True when the optional dashboard integration is loaded.

    Reads the loaded-components set defensively: ``async_setup`` may run before
    the dashboard is loaded, and the attribute is absent on a minimal core
    object. A missing dashboard must never raise here, so every access is
    guarded and the answer defaults to ``False``.
    """
    config = getattr(hass, "config", None)
    components = getattr(config, "components", None)
    if components is None:
        return False
    return DASHBOARD_DOMAIN in components


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up the integration itself, without the dashboard.

    Nothing is configured from ``configuration.yaml``. Setup registers what is
    shared by the whole installation and has nothing to do with a thermostat: the
    feature-manager factory, the configuration WebSocket commands, and the
    dashboard contribution when the dashboard is present. It must succeed with
    ``vtherm_dashboard`` absent — which is the case when the component set does
    not contain it, and also when the set is not readable at all.
    """
    del config
    factory.register_factory(hass)
    async_register_commands(hass)
    _subscribe_config_changes(hass)
    await _async_register_ui_plugin(hass)
    return True


# ---------------------------------------------------------------------------
# Dashboard contribution
# ---------------------------------------------------------------------------


def _read_manifest_version() -> str:
    """Read the integration version from the shipped manifest.

    Called once, at import time, and never from the event loop: reading a file is
    a blocking operation, and Home Assistant reports a module-level import for
    doing it inside a coroutine. The import of a custom component runs off the
    loop precisely so that this kind of work belongs there.

    The version is part of the module URL, so the browser loads the new bundle
    after an update instead of a cached one. A missing or unreadable manifest
    yields ``"0"``: it only weakens the cache busting, never the setup.
    """
    try:
        manifest = Path(__file__).parent / "manifest.json"
        return str(json.loads(manifest.read_text(encoding="utf-8"))["version"])
    except (OSError, KeyError, ValueError):
        return "0"


#: The version of the shipped manifest, read once when the module is imported.
MANIFEST_VERSION: str = _read_manifest_version()


async def _async_register_ui_plugin(hass: HomeAssistant) -> None:
    """Serve and declare the UI module, only when the dashboard is loaded.

    The dashboard is an optional companion, never a requirement: when it is
    absent nothing is served, nothing is declared, and no error nor warning is
    logged. A dashboard installed later is picked up on the next reload of this
    integration, which is the documented behaviour.

    Both the static path and the declaration are guarded, because Home Assistant
    calls ``async_setup`` and ``async_setup_entry`` on the same instance and a
    reload runs the declaration again.
    """
    if not dashboard_available(hass):
        return

    data = registry.domain_data(hass)
    if data.get(DATA_UI_PLUGIN_REGISTERED) is True:
        return

    if data.get(DATA_STATIC_PATH_REGISTERED) is not True:
        try:
            await hass.http.async_register_static_paths(
                [StaticPathConfig(STATIC_URL, str(WWW_DIR), cache_headers=False)]
            )
        except RuntimeError:
            _LOGGER.exception("%s - cannot serve the dashboard bundle at %s", DOMAIN, STATIC_URL)
            return
        data[DATA_STATIC_PATH_REGISTERED] = True

    api = VThermAPI.get_vtherm_api(hass)
    if api is None:
        # The dashboard is loaded but the shared API is not: declaring through a
        # missing API would raise, and the contribution can only be declared
        # through it. Not declaring it is not an error of this plugin.
        return
    api.register_ui_plugin(
        DOMAIN,
        f"{STATIC_URL}/{UI_BUNDLE_NAME}?v={MANIFEST_VERSION}",
        DASHBOARD_VERSION,
    )
    data[DATA_UI_PLUGIN_REGISTERED] = True
    _LOGGER.debug("%s - UI contribution declared to the dashboard", DOMAIN)


def _async_unregister_ui_plugin(hass: HomeAssistant) -> None:
    """Withdraw the dashboard declaration, so a reload declares it again.

    Only the declaration is withdrawn: Home Assistant has no API to unregister a
    static path, so the served file stays reachable until the process ends. That
    is harmless — the module is inert until the dashboard imports it, and the
    dashboard only imports what it was told about.

    The declaration is withdrawn only if this instance made it, which is what the
    flag records: unregistering a declaration another instance owns would remove
    a plugin the user still sees.
    """
    data = registry.domain_data(hass)
    if data.pop(DATA_UI_PLUGIN_REGISTERED, None) is None:
        return
    api = VThermAPI.get_vtherm_api(hass)
    if api is not None:
        api.unregister_ui_plugin(DOMAIN)
    _LOGGER.debug("%s - UI contribution withdrawn", DOMAIN)


# ---------------------------------------------------------------------------
# Entry lifecycle
# ---------------------------------------------------------------------------


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the platform before reconciling its per-thermostat switches."""
    _subscribe_config_changes(hass)

    # The configuration API is served by this integration, not by an entry: the
    # commands must answer for a thermostat whose entry does not exist yet, which
    # is exactly what the card does before the user saves anything. Registration is
    # guarded inside, so a reload does not duplicate it.
    async_register_commands(hass)

    # The factory is normally registered by ``async_setup``. It is registered
    # here too because Home Assistant may load the entry without having run the
    # integration setup in a test, and because an unload removes it.
    factory.register_factory(hass)
    await _async_register_ui_plugin(hass)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async with _reconcile_lock(hass):
        registry.domain_data(hass).setdefault(registry.DATA_ENTRIES, {})[
            entry.entry_id
        ] = entry
        await _async_reconcile(hass)
    return True


@callback
def _subscribe_config_changes(hass: HomeAssistant) -> None:
    data = registry.domain_data(hass)
    if DATA_CONFIG_SUBSCRIBED in data:
        return

    @callback
    def changed(change: ConfigEntryChange, entry: ConfigEntry) -> None:
        if entry.domain == DOMAIN:
            hass.async_create_task(config_store.async_refresh_managers(hass, entry))
        if entry.domain == VT_DOMAIN or (
            entry.domain == DOMAIN and change is not ConfigEntryChange.ADDED
        ):
            hass.async_create_task(_async_reconcile_changes(hass))

    @callback
    def registry_changed(event: Event) -> None:
        entity_id = event.data["entity_id"]
        if entity_id.startswith("climate."):
            hass.async_create_task(_async_reconcile_changes(hass))

    data[DATA_CONFIG_SUBSCRIBED] = (
        async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, changed),
        hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, registry_changed),
    )


def _reconcile_lock(hass: HomeAssistant) -> asyncio.Lock:
    return registry.domain_data(hass).setdefault(DATA_RECONCILE_LOCK, asyncio.Lock())


async def _async_reconcile_changes(hass: HomeAssistant) -> None:
    async with _reconcile_lock(hass):
        await _async_reconcile(hass)


async def _async_reconcile(hass: HomeAssistant) -> None:
    """Reconcile switches against the available platforms while holding the lock."""
    eligible = set(registry.eligible_thermostats(hass))
    created = registry.domain_data(hass).get(registry.DATA_CREATED, {})
    for vtherm_uid, entry_id in list(created.items()):
        host = registry.hosting_entry(hass, vtherm_uid)
        if vtherm_uid not in eligible or host is None or host.entry_id != entry_id:
            await registry.async_remove_controls(
                hass, vtherm_uid, remove_registry=vtherm_uid not in eligible
            )

    for vtherm_uid in sorted(eligible):
        try:
            registry.ensure_entities(hass, vtherm_uid)
        except ConfigEntryError as err:
            _LOGGER.error(
                "Follow device changes: %s cannot get its switch: %s",
                registry.thermostat_name(hass, vtherm_uid),
                _describe(err),
            )


def _describe(err: ConfigEntryError) -> str:
    """Return a readable reason from a translation-aware config entry error."""
    placeholders = getattr(err, "translation_placeholders", None) or {}
    key = getattr(err, "translation_key", None) or str(err)
    return f"{key}: {placeholders}" if placeholders else str(key)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a platform and move its switches to an applicable loaded entry."""
    async with _reconcile_lock(hass):
        data = registry.domain_data(hass)
        entries = data.setdefault(registry.DATA_ENTRIES, {})
        unloading = data.setdefault(registry.DATA_UNLOADING, set())
        unloading.add(entry.entry_id)
        try:
            if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
                return False
            entries.pop(entry.entry_id, None)
            await _async_reconcile(hass)
            if not entries:
                registry.cancel_all_adoption_retries(hass)
                _async_unregister_ui_plugin(hass)
                factory.unregister_factory(hass)
            return True
        finally:
            unloading.discard(entry.entry_id)
