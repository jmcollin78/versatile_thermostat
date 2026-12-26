# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

"""Test the Security featrure"""

from unittest.mock import patch, call, PropertyMock, MagicMock, AsyncMock
from datetime import timedelta, datetime
import logging
import asyncio

from homeassistant.helpers.device_registry import DeviceInfo

from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)
from custom_components.versatile_thermostat.thermostat_switch import (
    ThermostatOverSwitch,
)
from custom_components.versatile_thermostat import (
    _remove_core_auto_start_stop_entities,
    async_migrate_entry,
    async_setup_entry,
)
from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

logging.getLogger().setLevel(logging.DEBUG)


@pytest.mark.parametrize(
    "thermostat_type, device_power, expected_power_unit",
    [
        (CONF_THERMOSTAT_SWITCH, 99, POWER_UNIT_KILO_WATT),
        (CONF_THERMOSTAT_SWITCH, 100, POWER_UNIT_KILO_WATT),
        (CONF_THERMOSTAT_SWITCH, 101, POWER_UNIT_WATT),
        (CONF_THERMOSTAT_CENTRAL_CONFIG, None, POWER_UNIT_AUTO),
    ],
)
async def test_migration_freezes_power_unit_from_legacy_configuration(
    hass: HomeAssistant,
    thermostat_type,
    device_power,
    expected_power_unit,
):
    """Migration preserves the legacy unit heuristic, including its boundary."""
    data = {
        CONF_NAME: "migrationName",
        CONF_THERMOSTAT_TYPE: thermostat_type,
    }
    if device_power is not None:
        data[CONF_DEVICE_POWER] = device_power

    config_entry = MockConfigEntry(
        version=2,
        minor_version=3,
        domain=DOMAIN,
        title="Migration power unit",
        unique_id=f"migration-power-unit-{thermostat_type}-{device_power}",
        data=data,
    )
    config_entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, config_entry) is True
    assert config_entry.data[CONF_POWER_UNIT] == expected_power_unit


async def test_migration_removes_obsolete_auto_tpi_keys(hass: HomeAssistant):
    """Migration to 2.5 removes the Auto TPI settings that are no longer used and keeps the others."""
    data = {
        CONF_NAME: "migrationName",
        CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
        "auto_tpi_mode": True,
        "heater_heating_time": 15,
        "auto_tpi_continuous_kext": True,
        "auto_tpi_learning_type": "discovery",
        "auto_tpi_enable_advanced_settings": False,
        "heater_cooling_time": 20,
        "auto_tpi_calculation_method": "average",
        "auto_tpi_ema_alpha": 0.15,
        "auto_tpi_avg_initial_weight": 1,
        "auto_tpi_heating_rate": 0.3,
        "auto_tpi_cooling_rate": 1.0,
        "auto_tpi_aggressiveness": 1.0,
        "auto_tpi_ema_decay_rate": 0.08,
        "auto_tpi_continuous_kext_alpha": 0.04,
    }
    config_entry = MockConfigEntry(
        version=2,
        minor_version=4,
        domain=DOMAIN,
        title="Migration auto TPI",
        unique_id="migration-auto-tpi",
        data=data,
    )
    config_entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, config_entry) is True
    assert (config_entry.version, config_entry.minor_version) == (2, 6)
    for key in OBSOLETE_AUTO_TPI_KEYS:
        assert key not in config_entry.data
    assert config_entry.data["auto_tpi_mode"] is True
    assert config_entry.data["heater_heating_time"] == 15
    assert config_entry.data["auto_tpi_continuous_kext"] is True


# @pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_migration_security_safety(
    hass: HomeAssistant,
    skip_hass_states_is_state,
):
    """Tests the migration of security parameters to safety in English"""
    central_config_entry = MockConfigEntry(
        # old version is 2.0
        version=2,
        minor_version=0,
        domain=DOMAIN,
        title="TheCentralConfigMockName",
        unique_id="centralConfigUniqueId",
        data={
            CONF_NAME: "migrationName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_UNDERLYING_LIST: ["switch.under1"],
            "security_delay_min": 61,
            "security_min_on_percent": 0.5,
            "security_default_on_percent": 0.2,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_MINIMAL_ACTIVATION_DELAY: 10,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
        },
    )

    central_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(central_config_entry.entry_id)
    assert central_config_entry.state is ConfigEntryState.LOADED

    entity: ThermostatOverSwitch = search_entity(hass, "climate.migrationname", "climate")

    assert entity is not None

    assert entity.safety_manager.safety_min_on_percent == 0.5
    assert entity.safety_manager.safety_default_on_percent == 0.2
    assert entity.safety_manager.safety_delay_min == 61

    entity.remove_thermostat()


async def test_migration_of_central_config(
    hass: HomeAssistant,
    skip_hass_states_is_state,
):
    """Tests the clean_central_config_doubon of base_thermostat"""
    central_config_entry = MockConfigEntry(
        version=2,
        minor_version=0,
        domain=DOMAIN,
        title="TheCentralConfigMockName",
        unique_id="centralConfigUniqueId",
        data={
            CONF_NAME: CENTRAL_CONFIG_NAME,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CENTRAL_CONFIG,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_TPI_COEF_INT: 0.5,
            CONF_TPI_COEF_EXT: 0.02,
            CONF_MINIMAL_ACTIVATION_DELAY: 11,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 61,
            CONF_SAFETY_MIN_ON_PERCENT: 0.5,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.2,
            # The old central_boiler parameter
            "add_central_boiler_control": True,
            CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.pompe_chaudiere/switch.turn_on",
            CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.pompe_chaudiere/switch.turn_off",
            CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 10,
        },
    )

    central_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(central_config_entry.entry_id)
    assert central_config_entry.state is ConfigEntryState.LOADED

    entity: ThermostatOverClimate = search_entity(hass, "climate.thecentralconfigmockname", "climate")

    assert entity is None

    assert count_entities(hass, "climate.thecentralconfigmockname", "climate") == 0

    # Test that VTherm API find the CentralConfig
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    central_configuration = api.find_central_configuration()
    assert central_configuration is not None

    assert central_config_entry.data.get(CONF_USE_CENTRAL_BOILER_FEATURE) is True

    # Test that VTherm API have any central boiler entities
    # It should have been migrated and initialized
    assert api.central_boiler_manager.nb_active_device_for_boiler == 0
    assert api.central_boiler_manager.nb_active_device_for_boiler_threshold == 0  # the default value is 0


async def test_migration_offset_calibration_configured(
    hass: HomeAssistant,
    skip_hass_states_is_state,
):
    """Tests the migration of security parameters to safety in English"""
    config_entry = MockConfigEntry(
        # old version is 2.1
        version=2,
        minor_version=1,
        domain=DOMAIN,
        title="TheCentralConfigMockName",
        unique_id="centralConfigUniqueId",
        data={
            CONF_NAME: "migrationName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_UNDERLYING_LIST: ["climate.under1", "climate.under2"],
            "safety_delay_min": 61,
            "safety_min_on_percent": 0.5,
            "safety_default_on_percent": 0.2,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.6,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_OFFSET_CALIBRATION_LIST: ["number.calib1", "number.calib2"],
            CONF_OPENING_DEGREE_LIST: ["number.opening1", "number.opening2"],
            CONF_CLOSING_DEGREE_LIST: ["number.closing1", "number.closing2"],
        },
    )

    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.LOADED

    entity: ThermostatOverClimate = search_entity(hass, "climate.migrationname", "climate")

    assert entity is not None

    new_config_entry = hass.config_entries.async_get_entry(config_entry.entry_id)
    assert new_config_entry is not None
    assert new_config_entry.data.get(CONF_SYNC_DEVICE_INTERNAL_TEMP) is True
    assert new_config_entry.data.get(CONF_SYNC_WITH_CALIBRATION) is True
    assert new_config_entry.data.get(CONF_SYNC_ENTITY_LIST) == ["number.calib1", "number.calib2"]

    assert entity.has_sync_entities is True
    assert entity.is_sync_with_calibration is True
    assert entity.sync_entity_ids == ["number.calib1", "number.calib2"]

    entity.remove_thermostat()


async def test_migration_offset_calibration_not_configured(
    hass: HomeAssistant,
    skip_hass_states_is_state,
):
    """Tests the migration of security parameters to safety in English"""
    config_entry = MockConfigEntry(
        # old version is 2.1
        version=2,
        minor_version=1,
        domain=DOMAIN,
        title="TheCentralConfigMockName",
        unique_id="centralConfigUniqueId",
        data={
            CONF_NAME: "migrationName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_UNDERLYING_LIST: ["climate.under1", "climate.under2"],
            "safety_delay_min": 61,
            "safety_min_on_percent": 0.5,
            "safety_default_on_percent": 0.2,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.6,
            CONF_TPI_COEF_EXT: 0.1,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_OFFSET_CALIBRATION_LIST: [],
            CONF_OPENING_DEGREE_LIST: ["number.opening1", "number.opening2"],
            CONF_CLOSING_DEGREE_LIST: [],
        },
    )

    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.LOADED

    entity: ThermostatOverClimate = search_entity(hass, "climate.migrationname", "climate")

    assert entity is not None

    new_config_entry = hass.config_entries.async_get_entry(config_entry.entry_id)
    assert new_config_entry is not None
    assert new_config_entry.data.get(CONF_SYNC_DEVICE_INTERNAL_TEMP) is False
    assert new_config_entry.data.get(CONF_SYNC_WITH_CALIBRATION) is False
    assert new_config_entry.data.get(CONF_SYNC_ENTITY_LIST) is None

    assert entity.has_sync_entities is False
    assert entity.is_sync_with_calibration is False
    assert entity.sync_entity_ids == []

    entity.remove_thermostat()


def _register_feature_entity(registry, entry, entity_id, unique_id):
    """Register one entity as if the legacy core platform had created it."""
    return registry.async_get_or_create(
        entity_id.split(".", 1)[0],
        DOMAIN,
        unique_id,
        config_entry=entry,
        suggested_object_id=entity_id.split(".", 1)[1],
    )


def _legacy_auto_start_stop_entry(version: int = 2, minor_version: int = 5) -> MockConfigEntry:
    """Build a 2.5 over_climate entry carrying legacy core auto-start/stop keys."""
    return MockConfigEntry(
        version=version,
        minor_version=minor_version,
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="autoStartStopMigrationId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            "use_auto_start_stop_feature": True,
            "auto_start_stop_level": "auto_start_stop_medium",
            "auto_start_stop_migrated_by": "vtherm_auto_start_stop",
            "auto_start_stop_entity_ids": {
                "switch": "switch.old_enable",
                "select": "select.old_stop_mode",
            },
        },
    )


async def test_migration_2_6_removes_obsolete_auto_start_stop_keys_and_entities(hass: HomeAssistant):
    """Migration to 2.6 drops legacy auto-start/stop keys and removes orphaned core entities."""
    from homeassistant.helpers import entity_registry as er

    entry = _legacy_auto_start_stop_entry()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)

    # Unique IDs embed the device name at creation time (still matched after a rename).
    switch_entity = _register_feature_entity(
        registry, entry, "switch.old_name_enable", "renamed_enable_auto_start_stop"
    )
    select_entity = _register_feature_entity(
        registry, entry, "select.old_name_mode", "renamed_auto_start_stop_stop_mode"
    )
    climate_entity = _register_feature_entity(
        registry, entry, "climate.theoverclimatemockname", "theoverclimatemockname"
    )

    assert await async_migrate_entry(hass, entry) is True
    assert (entry.version, entry.minor_version) == (2, 6)
    for key in OBSOLETE_AUTO_START_STOP_KEYS:
        assert key not in entry.data
    assert entry.data[CONF_NAME] == "TheOverClimateMockName"
    assert entry.data[CONF_UNDERLYING_LIST] == ["climate.mock_climate"]

    # Orphaned core switch/select are removed while the thermostat climate entity remains.
    assert registry.async_get(switch_entity.entity_id) is None
    assert registry.async_get(select_entity.entity_id) is None
    assert registry.async_get(climate_entity.entity_id) == climate_entity

    # Running migration a second time is a no-op.
    assert await async_migrate_entry(hass, entry) is True
    assert (entry.version, entry.minor_version) == (2, 6)


async def test_migration_2_6_cleanup_ignores_other_entries_and_platforms(hass: HomeAssistant):
    """Orphaned entity cleanup is scoped to the migrated entry and the VT platform."""
    from homeassistant.helpers import entity_registry as er

    entry = _legacy_auto_start_stop_entry()
    other = _legacy_auto_start_stop_entry()
    entry.add_to_hass(hass)
    other.add_to_hass(hass)
    registry = er.async_get(hass)

    own_switch = _register_feature_entity(
        registry, entry, "switch.migrated_enable", "migrated_enable_auto_start_stop"
    )
    other_switch = _register_feature_entity(
        registry, other, "switch.other_enable", "other_enable_auto_start_stop"
    )
    foreign_switch = registry.async_get_or_create(
        "switch",
        "vtherm_auto_start_stop",
        "plugin_enable_auto_start_stop",
        config_entry=entry,
    )

    assert await async_migrate_entry(hass, entry) is True

    assert registry.async_get(own_switch.entity_id) is None
    assert registry.async_get(other_switch.entity_id) == other_switch
    assert registry.async_get(foreign_switch.entity_id) == foreign_switch


async def test_cleanup_without_created_entities_is_harmless(hass: HomeAssistant, caplog):
    """Nothing is removed and no error is logged when no legacy entities exist."""
    entry = _legacy_auto_start_stop_entry()
    entry.add_to_hass(hass)

    with caplog.at_level(logging.ERROR):
        assert _remove_core_auto_start_stop_entities(hass, entry) == 0

    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.parametrize("minor_version", [5, 6])
@pytest.mark.parametrize("enabled", [False, True])
async def test_heating_failure_cleanup_for_old_and_current_entries(hass: HomeAssistant, minor_version, enabled, caplog):
    """The cleanup preserves unrelated entries and plugin entities at either version."""
    from homeassistant.helpers import entity_registry as er

    entry = MockConfigEntry(
        version=2,
        minor_version=minor_version,
        domain=DOMAIN,
        title="Migration",
        data={CONF_NAME: "Migration", CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
              **{key: "legacy" for key in OBSOLETE_HEATING_FAILURE_DETECTION_KEYS},
              "use_heating_failure_detection_feature": enabled},
    )
    other = MockConfigEntry(domain=DOMAIN, title="Other", data={CONF_NAME: "Other"})
    entry.add_to_hass(hass)
    other.add_to_hass(hass)
    registry = er.async_get(hass)
    legacy = _register_feature_entity(registry, entry, "binary_sensor.renamed", "old_name_heating_failure_state")
    other_legacy = _register_feature_entity(registry, other, "binary_sensor.other", "other_heating_failure_state")
    plugin = registry.async_get_or_create("binary_sensor", "vtherm_heating_failure_detection",
                                          "plugin_heating_failure_state", config_entry=entry)
    unrelated = _register_feature_entity(registry, entry, "binary_sensor.safety", "old_name_safety_state")

    if minor_version == 5:
        assert await async_migrate_entry(hass, entry)
    else:
        with patch("custom_components.versatile_thermostat.VersatileThermostatAPI.get_vtherm_api") as get_api, \
             patch.object(hass.config_entries, "async_forward_entry_setups", new_callable=AsyncMock):
            get_api.return_value.init_vtherm_links = AsyncMock()
            assert await async_setup_entry(hass, entry)
            assert await async_setup_entry(hass, entry)

    assert (entry.version, entry.minor_version) == (2, 6)
    assert not any(key in entry.data for key in OBSOLETE_HEATING_FAILURE_DETECTION_KEYS)
    assert entry.data[CONF_NAME] == "Migration"
    assert registry.async_get(legacy.entity_id) is None
    assert registry.async_get(other_legacy.entity_id) == other_legacy
    assert registry.async_get(plugin.entity_id) == plugin
    assert registry.async_get(unrelated.entity_id) == unrelated
    notices = [record for record in caplog.records if "removed legacy heating failure detection settings" in record.message]
    assert len(notices) == int(enabled)


@pytest.mark.parametrize("minor_version", [5, 6])
@pytest.mark.parametrize("mode", ["auto_fan_high", "auto_fan_none", None])
async def test_auto_fan_cleanup_for_old_and_current_entries(hass: HomeAssistant, minor_version, mode, caplog):
    """Remove obsolete settings once without modifying unrelated entry data."""
    data = {CONF_NAME: "Migration", CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE}
    if mode is not None:
        data["auto_fan_mode"] = mode
    entry = MockConfigEntry(
        version=2, minor_version=minor_version, domain=DOMAIN, title="Migration", data=data
    )
    entry.add_to_hass(hass)
    if minor_version == 5:
        assert await async_migrate_entry(hass, entry)
        assert await async_migrate_entry(hass, entry)
    else:
        with patch("custom_components.versatile_thermostat.VersatileThermostatAPI.get_vtherm_api") as get_api, \
             patch.object(hass.config_entries, "async_forward_entry_setups", new_callable=AsyncMock):
            get_api.return_value.init_vtherm_links = AsyncMock()
            assert await async_setup_entry(hass, entry)
            assert await async_setup_entry(hass, entry)
    assert (entry.version, entry.minor_version) == (2, 6)
    assert "auto_fan_mode" not in entry.data
    assert entry.data[CONF_NAME] == "Migration"
    assert entry.data[CONF_THERMOSTAT_TYPE] == CONF_THERMOSTAT_CLIMATE
    notices = [record for record in caplog.records if "removed legacy auto fan settings" in record.message]
    assert len(notices) == int(mode == "auto_fan_high")


async def test_follow_underlying_switch_removed_at_setup(hass: HomeAssistant):
    """The orphaned core follow-underlying switch is removed, other entities are kept."""
    from homeassistant.helpers import entity_registry as er

    entry = MockConfigEntry(
        version=2,
        minor_version=6,
        domain=DOMAIN,
        title="Migration",
        data={CONF_NAME: "Migration", CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE},
    )
    other = MockConfigEntry(domain=DOMAIN, title="Other", data={CONF_NAME: "Other"})
    entry.add_to_hass(hass)
    other.add_to_hass(hass)
    registry = er.async_get(hass)
    legacy = _register_feature_entity(registry, entry, "switch.renamed_follow", "Old Name_follow_underlying_temp_change")
    other_legacy = _register_feature_entity(registry, other, "switch.other_follow", "Other_follow_underlying_temp_change")
    plugin = registry.async_get_or_create("switch", "vtherm_follow_device_changes", "plugin_follow_underlying_temp_change", config_entry=entry)
    unrelated = _register_feature_entity(registry, entry, "switch.migration_other", "Migration_other_switch")

    with patch("custom_components.versatile_thermostat.VersatileThermostatAPI.get_vtherm_api") as get_api, patch.object(
        hass.config_entries, "async_forward_entry_setups", new_callable=AsyncMock
    ):
        get_api.return_value.init_vtherm_links = AsyncMock()
        assert await async_setup_entry(hass, entry)
        # A second setup (reload) is a no-op.
        assert await async_setup_entry(hass, entry)

    assert registry.async_get(legacy.entity_id) is None
    assert registry.async_get(other_legacy.entity_id) == other_legacy
    assert registry.async_get(plugin.entity_id) == plugin
    assert registry.async_get(unrelated.entity_id) == unrelated
