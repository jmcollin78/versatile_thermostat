# pylint: disable=protected-access, unused-argument, line-too-long
"""Guards against the Home Assistant climate and device info deprecations.

Home Assistant 2026.11 deprecated the non native temperature members of
ClimateEntity and the mapping accessors of DeviceInfo, removed in 2027.11 and
2027.12. These tests fail as soon as a VTherm class provides a deprecated name
without its replacement, so the migration cannot silently regress.
"""

from datetime import datetime, timezone
import logging
import asyncio
from types import MappingProxyType
from unittest.mock import AsyncMock, MagicMock

import pytest

from homeassistant.components.climate import ClimateEntity
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import ChildDeviceInfo, DeviceInfo
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.commons import read_device_model
from custom_components.versatile_thermostat.select import CentralModeSelect
from custom_components.versatile_thermostat.const import (
    CONF_CYCLE_MIN,
    CONF_DEVICE_POWER,
    CONF_EXTERNAL_TEMP_SENSOR,
    CONF_MINIMAL_ACTIVATION_DELAY,
    CONF_MINIMAL_DEACTIVATION_DELAY,
    CONF_NAME,
    CONF_PROP_FUNCTION,
    CONF_SAFETY_DEFAULT_ON_PERCENT,
    CONF_SAFETY_DELAY_MIN,
    CONF_SAFETY_MIN_ON_PERCENT,
    CONF_STEP_TEMPERATURE,
    CONF_TEMP_MAX,
    CONF_TEMP_MIN,
    CONF_TEMP_SENSOR,
    CONF_THERMOSTAT_CLIMATE,
    CONF_THERMOSTAT_SWITCH,
    CONF_THERMOSTAT_TYPE,
    CONF_TPI_COEF_EXT,
    CONF_TPI_COEF_INT,
    CONF_UNDERLYING_LIST,
    CONF_USE_MOTION_FEATURE,
    CONF_USE_POWER_FEATURE,
    CONF_USE_PRESENCE_FEATURE,
    CONF_USE_WINDOW_FEATURE,
    CENTRAL_MODE_FROST_PROTECTION,
    DOMAIN,
    PROPORTIONAL_FUNCTION_TPI,
)
from custom_components.versatile_thermostat.feature_central_power_manager import (
    FeatureCentralPowerManager,
)
from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)
from custom_components.versatile_thermostat.thermostat_climate_valve import (
    ThermostatOverClimateValve,
)
from custom_components.versatile_thermostat.thermostat_prop import ThermostatProp
from custom_components.versatile_thermostat.thermostat_switch import (
    ThermostatOverSwitch,
)
from custom_components.versatile_thermostat.thermostat_valve import ThermostatOverValve
from custom_components.versatile_thermostat.vtherm_central_api import (
    VersatileThermostatAPI,
)

from .commons import (
    MockClimate,
    MockConfigEntry,
    MockSwitch,
    create_and_register_mock_climate,
    create_thermostat,
    send_temperature_change_event,
)

VTHERM_CLASSES = [
    BaseThermostat,
    ThermostatProp,
    ThermostatOverSwitch,
    ThermostatOverValve,
    ThermostatOverClimate,
    ThermostatOverClimateValve,
]

# Names deprecated by ClimateEntity, with the member which replaces them.
DEPRECATED_CLIMATE_NAMES = {
    "temperature_unit": "native_temperature_unit",
    "current_temperature": "native_current_temperature",
    "target_temperature": "native_target_temperature",
    "target_temperature_high": "native_target_temperature_high",
    "target_temperature_low": "native_target_temperature_low",
}

# VTherm keeps these names as its own public contract for the plugins. They are
# served by the native members, so they are VTherm properties and not the Home
# Assistant descriptors.
VTHERM_CONTRACT_NAMES = ("current_temperature", "target_temperature")


def _declared_in(cls, name: str) -> bool:
    """True if the class itself declares the member."""
    return name in vars(cls)


def _owner_of_native(name: str):
    """Return the VTherm class declaring the native member."""
    for cls in (BaseThermostat, ThermostatOverClimate):
        if _declared_in(cls, name):
            return cls
    return None


def test_no_vtherm_class_provides_a_deprecated_name_without_its_replacement():
    """Providing a deprecated name alone makes Home Assistant report the class."""
    for cls in VTHERM_CLASSES:
        for deprecated, replacement in DEPRECATED_CLIMATE_NAMES.items():
            if not _declared_in(cls, deprecated):
                continue
            assert _owner_of_native(replacement) is not None, f"{cls.__name__} provides the deprecated {deprecated} " f"without {replacement}"


def test_native_temperature_members_are_vtherm_properties():
    """The native members read the live VTherm state through a plain property."""
    for name in DEPRECATED_CLIMATE_NAMES.values():
        owner = _owner_of_native(name)
        assert owner is not None, f"{name} is not declared by a VTherm class"
        assert isinstance(vars(owner)[name], property), f"{owner.__name__}.{name} is not a property"


def test_vtherm_contract_names_are_served_by_vtherm():
    """The plugin contract names must not be Home Assistant deprecated descriptors."""
    for name in VTHERM_CONTRACT_NAMES:
        assert _declared_in(BaseThermostat, name), f"BaseThermostat does not declare {name}"
        assert isinstance(vars(BaseThermostat)[name], property), f"BaseThermostat.{name} is not a VTherm property"
        assert vars(ClimateEntity).get(name) is not vars(BaseThermostat)[name]


FOREIGN_DEVICE_INFOS = [
    pytest.param(DeviceInfo(model="another_integration"), id="device_info"),
    pytest.param(DeviceInfo(identifiers={("another_integration", "device")}), id="device_info_without_model"),
    pytest.param({"identifiers": {("another_integration", "device")}, "model": "another_integration"}, id="plain_mapping"),
    pytest.param(MappingProxyType({"identifiers": {("another_integration", "device")}}), id="mapping_without_model"),
    pytest.param(ChildDeviceInfo(identifiers={("another_integration", "device")}, parent_device_id="parent"), id="child_device_info"),
    pytest.param(None, id="no_device_info"),
]

DEVICE_INFOS_WITHOUT_MODEL = [
    pytest.param(DeviceInfo(identifiers={("another_integration", "device")}), id="device_info"),
    pytest.param(MappingProxyType({"identifiers": {("another_integration", "device")}}), id="mapping"),
    pytest.param(ChildDeviceInfo(identifiers={("another_integration", "device")}, parent_device_id="parent"), id="child_device_info"),
    pytest.param(None, id="no_device_info"),
]


def test_read_device_model_returns_the_model_of_a_device_info():
    """A `DeviceInfo` is read as a dataclass, without its deprecated mapping accessors."""
    assert read_device_model(DeviceInfo(model=DOMAIN)) == DOMAIN


def test_read_device_model_returns_the_model_of_a_mapping():
    """Home Assistant still accepts a plain mapping as device info."""
    assert read_device_model({"model": DOMAIN}) == DOMAIN


@pytest.mark.parametrize("device_info", DEVICE_INFOS_WITHOUT_MODEL)
def test_read_device_model_returns_none_without_a_model(device_info):
    """A device info shape without a model has no model, and never raises."""
    assert read_device_model(device_info) is None


def _climate_stub(device_info, name: str, use_central_config_temperature: bool = False) -> MagicMock:
    """Minimal climate entity exposing what the VTherm selection loops read."""
    entity = MagicMock()
    entity.entity_id = f"climate.{name}"
    entity.name = name
    entity.unique_id = name
    entity.device_info = device_info
    entity.async_startup = AsyncMock()
    entity.init_presets = AsyncMock()
    entity.update_states = AsyncMock()
    entity.check_central_mode = AsyncMock()
    entity.requested_state = MagicMock()
    entity.use_central_config_temperature = use_central_config_temperature
    return entity


def _climate_component(entities: list) -> MagicMock:
    """The climate platform component holding the entities the loops walk."""
    return type("Component", (), {"entities": entities})()


@pytest.mark.parametrize("foreign_device_info", FOREIGN_DEVICE_INFOS)
def test_central_power_manager_selects_vtherms_whatever_the_other_device_infos(foreign_device_info):
    """`DeviceInfo.get` is deprecated: the model is read from every device info shape."""
    hass = MagicMock()
    manager = FeatureCentralPowerManager(hass, "central_power_manager")

    vtherm = MagicMock()
    vtherm.device_info = DeviceInfo(model=DOMAIN)

    foreign = MagicMock()
    foreign.device_info = foreign_device_info

    hass.data = {"climate": _climate_component([vtherm, foreign])}

    assert manager.get_climate_components_entities() == [vtherm]


@pytest.mark.parametrize("foreign_device_info", FOREIGN_DEVICE_INFOS)
async def test_init_vtherm_links_starts_the_vtherms_whatever_the_other_device_infos(hass: HomeAssistant, foreign_device_info):
    """A foreign climate device info does not abort the links initialization."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)

    vtherm = _climate_stub(DeviceInfo(model=DOMAIN), "vtherm")
    foreign = _climate_stub(foreign_device_info, "foreign")
    hass.data["climate"] = _climate_component([foreign, vtherm])

    await api.init_vtherm_links(vtherm.unique_id)

    vtherm.async_startup.assert_awaited_once()
    foreign.async_startup.assert_not_awaited()


@pytest.mark.parametrize("foreign_device_info", FOREIGN_DEVICE_INFOS)
async def test_init_vtherm_preset_with_central_initializes_the_vtherms_whatever_the_other_device_infos(hass: HomeAssistant, foreign_device_info):
    """A foreign climate device info does not abort the central preset initialization."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)

    vtherm = _climate_stub(DeviceInfo(model=DOMAIN), "vtherm", use_central_config_temperature=True)
    foreign = _climate_stub(foreign_device_info, "foreign", use_central_config_temperature=True)
    hass.data["climate"] = _climate_component([foreign, vtherm])

    await api.init_vtherm_preset_with_central()

    vtherm.init_presets.assert_awaited_once()
    vtherm.requested_state.force_changed.assert_called_once()
    vtherm.update_states.assert_awaited_once()
    foreign.init_presets.assert_not_awaited()


@pytest.mark.parametrize("foreign_device_info", FOREIGN_DEVICE_INFOS)
async def test_notify_central_mode_change_reaches_the_vtherms_whatever_the_other_device_infos(hass: HomeAssistant, foreign_device_info):
    """A foreign climate device info does not abort the central mode notification."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    central_mode_select = MagicMock()
    central_mode_select.state = "manual"
    api.register_central_mode_select(central_mode_select)

    vtherm = _climate_stub(DeviceInfo(model=DOMAIN), "vtherm")
    foreign = _climate_stub(foreign_device_info, "foreign")
    hass.data["climate"] = _climate_component([foreign, vtherm])

    await api.notify_central_mode_change("auto")

    vtherm.check_central_mode.assert_awaited_once_with("manual", "auto")
    foreign.check_central_mode.assert_not_awaited()


async def test_central_mode_selector_publishes_immediately(hass: HomeAssistant):
    """A central mode request is published before downstream propagation."""
    central_mode_select = CentralModeSelect(
        hass,
        "central-config",
        "Central config",
        {CONF_NAME: "Central config"},
    )
    central_mode_select.hass = hass
    central_mode_select.async_write_ha_state = MagicMock()
    propagation_started = asyncio.Event()
    release_propagation = asyncio.Event()

    async def wait_for_propagation(*_args, **_kwargs):
        propagation_started.set()
        await release_propagation.wait()

    central_mode_select.notify_central_mode_change = AsyncMock(
        side_effect=wait_for_propagation
    )

    await central_mode_select.async_select_option(CENTRAL_MODE_FROST_PROTECTION)

    assert central_mode_select.current_option == CENTRAL_MODE_FROST_PROTECTION
    central_mode_select.async_write_ha_state.assert_called_once_with()
    assert propagation_started.is_set()

    release_propagation.set()
    await hass.async_block_till_done()
    central_mode_select.notify_central_mode_change.assert_awaited_once()


async def test_central_mode_notifications_start_concurrently(hass: HomeAssistant):
    """VTherms start receiving the same central mode before one finishes."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    central_mode_select = MagicMock()
    central_mode_select.state = "frost"
    api.register_central_mode_select(central_mode_select)

    started = asyncio.Event()
    release = asyncio.Event()
    started_count = 0

    async def wait_for_release(*_args):
        nonlocal started_count
        started_count += 1
        if started_count == 2:
            started.set()
        await release.wait()

    first = _climate_stub(DeviceInfo(model=DOMAIN), "first")
    second = _climate_stub(DeviceInfo(model=DOMAIN), "second")
    first.check_central_mode.side_effect = wait_for_release
    second.check_central_mode.side_effect = wait_for_release
    hass.data["climate"] = _climate_component([first, second])

    propagation = asyncio.create_task(api.notify_central_mode_change("auto"))
    await asyncio.wait_for(started.wait(), timeout=1)
    assert started_count == 2

    release.set()
    await propagation


async def test_central_mode_latest_request_wins(hass: HomeAssistant):
    """A newer central mode replaces an older propagation still in progress."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    central_mode_select = MagicMock()
    central_mode_select.state = "frost"
    api.register_central_mode_select(central_mode_select)

    received_modes = []
    old_propagation_started = asyncio.Event()
    release_old_propagation = asyncio.Event()

    async def record_mode(new_mode, _old_mode):
        received_modes.append(new_mode)
        if len(received_modes) == 1:
            old_propagation_started.set()
            await release_old_propagation.wait()

    vtherm = _climate_stub(DeviceInfo(model=DOMAIN), "vtherm")
    vtherm.check_central_mode.side_effect = record_mode
    hass.data["climate"] = _climate_component([vtherm])

    old_propagation = asyncio.create_task(api.notify_central_mode_change("auto"))
    await asyncio.wait_for(old_propagation_started.wait(), timeout=1)

    central_mode_select.state = "auto"
    new_propagation = asyncio.create_task(api.notify_central_mode_change("frost"))
    release_old_propagation.set()

    await asyncio.gather(old_propagation, new_propagation)
    assert received_modes == ["frost", "auto"]


async def test_central_mode_failure_does_not_stop_other_vtherms(hass: HomeAssistant):
    """A VTherm failure is isolated from the remaining notifications."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    central_mode_select = MagicMock()
    central_mode_select.state = "frost"
    api.register_central_mode_select(central_mode_select)

    failing = _climate_stub(DeviceInfo(model=DOMAIN), "failing")
    failing.check_central_mode.side_effect = RuntimeError("device unavailable")
    succeeding = _climate_stub(DeviceInfo(model=DOMAIN), "succeeding")
    hass.data["climate"] = _climate_component([failing, succeeding])

    await api.notify_central_mode_change("auto")

    failing.check_central_mode.assert_awaited_once_with("frost", "auto")
    succeeding.check_central_mode.assert_awaited_once_with("frost", "auto")


def _make_over_switch_entry(
    *,
    name: str = "TheOverSwitchMockName",
    unique_id: str = "uniqueIdSwitch",
    temp_min: float = 7.0,
    temp_max: float = 35.0,
    step: float = 0.5,
) -> MockConfigEntry:
    """Build a minimal over_switch MockConfigEntry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=name,
        unique_id=unique_id,
        data={
            CONF_NAME: name,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: temp_min,
            CONF_TEMP_MAX: temp_max,
            CONF_STEP_TEMPERATURE: step,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.0,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.0,
            CONF_DEVICE_POWER: 200,
        },
    )


def _make_over_climate_entry(
    *,
    name: str = "TheOverClimateMockName",
    unique_id: str = "uniqueIdClimate",
    temp_min: float = 7.0,
    temp_max: float = 35.0,
    step: float = 0.5,
) -> MockConfigEntry:
    """Build a minimal over_climate MockConfigEntry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=name,
        unique_id=unique_id,
        data={
            CONF_NAME: name,
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: temp_min,
            CONF_TEMP_MAX: temp_max,
            CONF_STEP_TEMPERATURE: step,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.0,
        },
    )


async def test_fahrenheit_over_switch_temperatures_have_no_double_conversion(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
    fake_underlying_switch: MockSwitch,
):
    """Native and state_attributes temperatures stay in Fahrenheit without double conversion."""
    hass.config.units = US_CUSTOMARY_SYSTEM

    entry = _make_over_switch_entry(temp_min=45.0, temp_max=95.0, step=1.0)
    entity = await create_thermostat(hass, entry, "climate.theoverswitchmockname")
    assert isinstance(entity, ThermostatOverSwitch)

    await send_temperature_change_event(entity, 68.0, datetime.now(timezone.utc), sleep=False)
    await entity.async_set_temperature(temperature=70.0)
    await hass.async_block_till_done()

    assert entity.native_temperature_unit == UnitOfTemperature.FAHRENHEIT
    assert entity.native_current_temperature == 68.0
    assert entity.current_temperature == 68.0
    assert entity.native_target_temperature == 70.0
    assert entity.target_temperature == 70.0

    attrs = entity.state_attributes
    assert attrs["current_temperature"] == 68.0
    assert attrs["temperature"] == 70.0

    state = hass.states.get(entity.entity_id)
    assert state is not None
    assert state.attributes["current_temperature"] == 68.0
    assert state.attributes["temperature"] == 70.0


async def test_fahrenheit_over_climate_temperatures_have_no_double_conversion(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Over-climate native and state_attributes temperatures stay in Fahrenheit without double conversion."""
    hass.config.units = US_CUSTOMARY_SYSTEM

    mock_climate = await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        min_temp=45.0,
        max_temp=95.0,
        step=1.0,
    )
    mock_climate._attr_native_temperature_unit = UnitOfTemperature.FAHRENHEIT
    mock_climate._attr_native_current_temperature = 68.0
    mock_climate._attr_native_target_temperature = 70.0
    mock_climate.async_write_ha_state()
    await hass.async_block_till_done()

    entry = _make_over_climate_entry(temp_min=45.0, temp_max=95.0, step=1.0)
    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert isinstance(entity, ThermostatOverClimate)

    await send_temperature_change_event(entity, 68.0, datetime.now(timezone.utc), sleep=False)
    await entity.async_set_temperature(temperature=70.0)
    await hass.async_block_till_done()

    assert entity.native_temperature_unit == UnitOfTemperature.FAHRENHEIT
    assert entity.native_current_temperature == 68.0
    assert entity.current_temperature == 68.0
    assert entity.native_target_temperature == 70.0
    assert entity.target_temperature == 70.0

    attrs = entity.state_attributes
    assert attrs["current_temperature"] == 68.0
    assert attrs["temperature"] == 70.0

    state = hass.states.get(entity.entity_id)
    assert state is not None
    assert state.attributes["current_temperature"] == 68.0
    assert state.attributes["temperature"] == 70.0


async def test_no_ha_deprecation_warnings_emitted_at_runtime(
    hass: HomeAssistant,
    caplog,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
    fake_underlying_switch: MockSwitch,
    fake_underlying_climate: MockClimate,
):
    """Initializing and driving real VTherm entities emits no Home Assistant deprecation warning."""
    caplog.clear()
    with (
        caplog.at_level(logging.WARNING, logger="homeassistant"),
        caplog.at_level(logging.WARNING, logger="homeassistant.helpers.deprecation"),
        caplog.at_level(logging.WARNING, logger="homeassistant.components.climate"),
    ):
        switch_entity = await create_thermostat(
            hass,
            _make_over_switch_entry(),
            "climate.theoverswitchmockname",
        )
        climate_entity = await create_thermostat(
            hass,
            _make_over_climate_entry(),
            "climate.theoverclimatemockname",
        )
        assert isinstance(switch_entity, ThermostatOverSwitch)
        assert isinstance(climate_entity, ThermostatOverClimate)

        now = datetime.now(timezone.utc)
        for entity, cur_temp, target_temp in (
            (switch_entity, 19.5, 21.0),
            (climate_entity, 19.0, 22.0),
        ):
            await send_temperature_change_event(entity, cur_temp, now, sleep=False)
            await entity.async_set_temperature(temperature=target_temp)
            await hass.async_block_till_done()

            assert entity.native_temperature_unit == UnitOfTemperature.CELSIUS
            assert entity.native_current_temperature == cur_temp
            assert entity.current_temperature == cur_temp
            assert entity.native_target_temperature == target_temp
            assert entity.target_temperature == target_temp
            attrs = entity.state_attributes
            assert attrs["current_temperature"] == cur_temp
            assert attrs["temperature"] == target_temp

        _ = climate_entity.native_target_temperature_high
        _ = climate_entity.native_target_temperature_low

    deprecation_warnings = [
        f"{record.name}: {record.getMessage()}"
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and (
            "provides the deprecated" in record.getMessage().lower()
            or "deprecated" in record.getMessage().lower()
            or "deviceinfo" in record.getMessage().lower()
        )
        and (
            "versatile_thermostat" in record.getMessage().lower()
            or record.name.startswith("homeassistant.helpers.deprecation")
            or record.name.startswith("homeassistant.helpers.frame")
            or record.name.startswith("homeassistant.components.climate")
        )
    ]
    assert deprecation_warnings == []
