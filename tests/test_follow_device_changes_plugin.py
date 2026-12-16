"""Verify the optional follow plugin across the core switch handover."""

import importlib.util
from unittest.mock import Mock

import pytest
from homeassistant.components.climate import HVACMode
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, mock_restore_cache
from vtherm_api.interfaces import InterfaceThermostatRuntime

from custom_components.versatile_thermostat.const import CONF_UNDERLYING_LIST

# An empty plugin directory is a valid namespace package, so the package alone
# does not tell whether the plugin is installed: the module used below does.
# A plugin which is installed but broken raises its own import error.
try:
    _plugin_spec = importlib.util.find_spec("custom_components.vtherm_follow_device_changes.manager")
except ModuleNotFoundError:
    _plugin_spec = None
if _plugin_spec is None:
    pytest.skip(
        "the optional vtherm_follow_device_changes plugin is not installed",
        allow_module_level=True,
    )

from custom_components.vtherm_follow_device_changes import config_store, registry
from custom_components.vtherm_follow_device_changes.const import (
    CONF_TARGET_VTHERM,
    DOMAIN,
    GLOBAL_ENTRY_UNIQUE_ID,
    MANAGER_NAME,
    THERMOSTAT_TYPE_CLIMATE,
    VT_DOMAIN,
)
from custom_components.vtherm_follow_device_changes.manager import FollowManager

from .commons import create_and_register_mock_climate, create_thermostat
from .test_inhibition import CLIMATE, PRESETS, climate_entry


def register_thermostat(
    hass: HomeAssistant, thermostat_type: str = THERMOSTAT_TYPE_CLIMATE
) -> tuple[MockConfigEntry, str]:
    """Create a VTherm config entry, device and climate registry entry."""
    entry = MockConfigEntry(
        domain=VT_DOMAIN,
        unique_id="config-id-is-not-the-climate-unique-id",
        data={"thermostat_type": thermostat_type},
    )
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(VT_DOMAIN, entry.entry_id)},
        name="Test thermostat",
    )
    er.async_get(hass).async_get_or_create(
        "climate", VT_DOMAIN, entry.entry_id, config_entry=entry, device_id=device.id
    )
    return entry, device.id


@pytest.mark.parametrize("deleted", [False, True])
async def test_adopt_unloaded_legacy_switch(hass, deleted):
    """Take over the existing registry entry without renaming the switch."""
    thermostat, device_id = register_thermostat(hass)
    host = MockConfigEntry(domain=DOMAIN, unique_id=GLOBAL_ENTRY_UNIQUE_ID)
    host.add_to_hass(hass)
    entities = er.async_get(hass)
    legacy = entities.async_get_or_create(
        "switch",
        VT_DOMAIN,
        "test_follow_underlying_temp_change",
        config_entry=thermostat,
        device_id=device_id,
        suggested_object_id="renamed_follow",
    )
    if deleted:
        entities.async_remove(legacy.entity_id)

    assert registry.prepare_entity_ids(hass, host, thermostat.entry_id)
    adopted = entities.async_get(legacy.entity_id)
    if not deleted:
        assert adopted.id == legacy.id
    assert adopted.unique_id == registry.switch_unique_id(thermostat.entry_id)
    assert adopted.platform == DOMAIN
    assert adopted.config_entry_id == host.entry_id
    assert adopted.device_id == device_id


async def test_dedicated_entry_can_host_switch_without_global(hass):
    """Scope a dedicated configuration to its own eligible thermostat."""
    thermostat, _ = register_thermostat(hass)
    other, _ = register_thermostat(hass)
    dedicated = MockConfigEntry(
        domain=DOMAIN, data={CONF_TARGET_VTHERM: thermostat.entry_id}
    )
    dedicated.add_to_hass(hass)
    added = []
    registry.register_callback(hass, "switch", dedicated.entry_id, added.extend)

    registry.ensure_entities(hass, thermostat.entry_id)
    registry.ensure_entities(hass, other.entry_id)

    assert [switch.vtherm_uid for switch in added] == [thermostat.entry_id]


async def test_switches_follow_plugin_configuration(hass, enable_custom_integrations):
    """Keep the live switches on eligible VTherm devices across entry changes."""
    hass.config.components.add(VT_DOMAIN)
    thermostat, device_id = register_thermostat(hass)
    other, other_device_id = register_thermostat(hass)
    register_thermostat(hass, "thermostat_over_switch")
    register_thermostat(hass, "thermostat_central_config")
    entities = er.async_get(hass)
    legacy = entities.async_get_or_create(
        "switch",
        VT_DOMAIN,
        "test_follow_underlying_temp_change",
        config_entry=thermostat,
        device_id=device_id,
        suggested_object_id="renamed_follow",
    )
    mock_restore_cache(hass, (State(legacy.entity_id, "on"),))
    runtime = Mock(spec=InterfaceThermostatRuntime, unique_id=thermostat.entry_id)
    manager = FollowManager(runtime, hass)
    manager.post_init({})
    assert not manager.enabled

    def assert_switches(expected):
        plugin_entities = {
            entry.unique_id: entry
            for entry in entities.entities.values()
            if entry.platform == DOMAIN
        }
        assert set(plugin_entities) == {
            registry.switch_unique_id(vt.entry_id) for vt, _, _ in expected
        }
        for vt, device, host in expected:
            registered = plugin_entities[registry.switch_unique_id(vt.entry_id)]
            assert registered.device_id == device
            assert registered.config_entry_id == host.entry_id
            assert hass.states.get(registered.entity_id).state in {"on", "off"}

    dedicated = config_store.build_dedicated_entry(hass, thermostat.entry_id, "Test")
    await hass.config_entries.async_add(dedicated)
    await hass.async_block_till_done()
    assert config_store.get_global_entry(hass) is None
    assert_switches([(thermostat, device_id, dedicated)])
    assert hass.states.get(legacy.entity_id).state == "on"
    assert manager.enabled
    for service, enabled in (("turn_off", False), ("turn_on", True)):
        await hass.services.async_call(
            "switch", service, {"entity_id": legacy.entity_id}, blocking=True
        )
        assert manager.enabled is enabled

    global_entry = MockConfigEntry(domain=DOMAIN, unique_id=GLOBAL_ENTRY_UNIQUE_ID)
    global_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(global_entry.entry_id)
    await hass.async_block_till_done()
    assert_switches(
        [(thermostat, device_id, dedicated), (other, other_device_id, global_entry)]
    )

    await hass.config_entries.async_remove(dedicated.entry_id)
    await hass.async_block_till_done()
    assert_switches(
        [(thermostat, device_id, global_entry), (other, other_device_id, global_entry)]
    )
    assert hass.states.get(legacy.entity_id).state == "on"

    dedicated = config_store.build_dedicated_entry(hass, thermostat.entry_id, "Test")
    await hass.config_entries.async_add(dedicated)
    await hass.async_block_till_done()
    assert_switches(
        [(thermostat, device_id, dedicated), (other, other_device_id, global_entry)]
    )
    assert hass.states.get(legacy.entity_id).state == "on"
    await hass.config_entries.async_remove(dedicated.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_reload(global_entry.entry_id)
    await hass.async_block_till_done()
    assert_switches(
        [(thermostat, device_id, global_entry), (other, other_device_id, global_entry)]
    )
    assert hass.states.get(legacy.entity_id).state == "on"

    await hass.config_entries.async_remove(global_entry.entry_id)
    await hass.async_block_till_done()
    assert_switches([])
    assert not manager.enabled


async def test_off_is_followed_after_plugin_loads_late(
    hass, fake_temp_sensor, fake_ext_temp_sensor
):
    """Follow a device's OFF after late plugin setup, without restarting VTherm."""
    first = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName")
    second = await create_and_register_mock_climate(hass, "other", "Other")
    thermostat_entry = climate_entry(
        **{CONF_UNDERLYING_LIST: [CLIMATE, second.entity_id]}
    )
    thermostat = await create_thermostat(
        hass, thermostat_entry, "climate.theoverclimatemockname", temps=PRESETS
    )
    await thermostat.async_set_hvac_mode(HVACMode.HEAT)
    await hass.async_block_till_done()
    assert thermostat.is_ready
    assert first.hvac_mode == second.hvac_mode == HVACMode.HEAT
    assert thermostat.get_feature_manager(MANAGER_NAME) is None

    entry = MockConfigEntry(domain=DOMAIN, unique_id=GLOBAL_ENTRY_UNIQUE_ID)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    switch_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, registry.switch_unique_id(thermostat.unique_id)
    )
    assert switch_id is not None
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": switch_id}, blocking=True
    )
    await first.async_set_hvac_mode(HVACMode.OFF)
    await hass.async_block_till_done()

    assert thermostat.requested_hvac_mode == HVACMode.OFF
    assert hass.states.get(thermostat.entity_id).state == HVACMode.OFF
    assert second.hvac_mode == HVACMode.OFF
