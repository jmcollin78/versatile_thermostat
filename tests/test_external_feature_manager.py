# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

"""Test that external feature managers (provided by plugins) are refreshed on each cycle."""

import asyncio
import logging
from datetime import datetime, timedelta

from unittest.mock import MagicMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntryState

from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat.base_manager import BaseFeatureManager
from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)
from custom_components.versatile_thermostat.vtherm_central_api import (
    VersatileThermostatAPI,
)

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import


class FakeExternalFeatureManager(BaseFeatureManager):
    """Minimal feature manager used to emulate an external plugin manager."""

    def __init__(self, thermostat) -> None:
        """Initialize the fake external feature manager."""
        super().__init__(thermostat, thermostat.hass, "fake_external_fm")
        self.post_init_calls = 0
        self.start_listening_calls = 0
        self.refresh_state_calls = 0

    def post_init(self, entry_infos) -> None:
        """Record the post_init call."""
        self.post_init_calls += 1

    async def start_listening(self) -> None:
        """Record the start_listening call."""
        self.start_listening_calls += 1

    async def refresh_state(self) -> bool:
        """Record the refresh_state call. Returns False (no change)."""
        self.refresh_state_calls += 1
        return False

    @property
    def is_configured(self) -> bool:
        """The fake manager is always configured."""
        return True

    @property
    def is_detected(self) -> bool:
        """The fake manager never detects anything."""
        return False


class FakeExternalPropFactory:
    """Minimal proportional algorithm factory used to emulate an external plugin."""

    name = "fake_external_prop"

    def create(self, thermostat):
        """Not used by these tests."""
        raise NotImplementedError


def _over_climate_entry() -> MockConfigEntry:
    """Build the over_climate entry used by the reload tests."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            "eco_temp": 17,
            "comfort_temp": 18,
            "boost_temp": 19,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        },
    )


async def _setup_only_entry(hass: HomeAssistant, entry: MockConfigEntry | None = None) -> MockConfigEntry:
    """Set up the only over_climate entry."""
    entry = entry or _over_climate_entry()
    await create_and_register_mock_climate(
        hass=hass,
        unique_id="mock_climate",
        name="MockClimateName",
        fan_modes=["1", "2", "3", "auto"],
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    return entry


class FakeExternalFeatureManagerFactory:
    """Minimal factory used to emulate an external feature manager plugin."""

    name = "fake_external_fm"

    def supports(self, thermostat) -> bool:
        """Only support over_climate thermostats (like the auto-fan plugin)."""
        return getattr(thermostat, "is_over_climate", False)

    def create(self, thermostat) -> FakeExternalFeatureManager:
        """Create the fake external feature manager."""
        return FakeExternalFeatureManager(thermostat)


class FakeAutoStartStopFeatureManagerFactory(FakeExternalFeatureManagerFactory):
    """Factory using the stable name reserved for auto-start/stop delegation."""

    name = "auto_start_stop"


async def test_late_factory_starts_manager_once(hass: HomeAssistant, fake_temp_sensor):
    """Register a manager on a running thermostat without restarting its lifecycle."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName")
    thermostat = await create_thermostat(
        hass, _over_climate_entry(), "climate.theoverclimatemockname"
    )
    assert thermostat.is_ready
    factory = FakeExternalFeatureManagerFactory()
    assert thermostat.get_feature_manager(factory.name) is None

    api.register_feature_manager(factory)
    await hass.async_block_till_done()
    manager = thermostat.get_feature_manager(factory.name)
    assert isinstance(manager, FakeExternalFeatureManager)
    assert manager.post_init_calls == manager.start_listening_calls == 1

    api.register_feature_manager(factory)
    await hass.async_block_till_done()
    assert thermostat.get_feature_manager(factory.name) is manager
    assert manager.post_init_calls == manager.start_listening_calls == 1


async def test_auto_start_stop_manager_prefers_external_stable_name(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """The access point resolves the external manager by its factory name."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFeatureManagerFactory())

    try:
        await _setup_only_entry(hass)
        entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
        assert entity

        external_manager = entity.get_feature_manager("auto_start_stop")
        assert external_manager is not None
        assert external_manager.name == entity.name
        assert external_manager.name != "auto_start_stop"
        assert entity.auto_start_stop_manager is external_manager
    finally:
        api.unregister_feature_manager("auto_start_stop")


class FakeHeatingFailureFeatureManagerFactory(FakeExternalFeatureManagerFactory):
    """Factory using the stable name of the heating failure detection."""

    name = "heating_failure_detection"


async def test_heating_failure_detection_uses_external_manager(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """The stable heating failure slot resolves to the external manager."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeHeatingFailureFeatureManagerFactory())

    try:
        await _setup_only_entry(hass)
        entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
        assert entity

        external_manager = entity.get_feature_manager("heating_failure_detection")
        assert isinstance(external_manager, FakeExternalFeatureManager)
    finally:
        api.unregister_feature_manager("heating_failure_detection")


async def test_heating_failure_detection_absent_without_plugin(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """No built-in manager occupies the heating failure slot."""
    await _setup_only_entry(hass)
    entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
    assert entity.get_feature_manager("heating_failure_detection") is None


async def test_auto_start_stop_manager_is_none_without_external_plugin(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """The access point returns None when no external auto-start/stop plugin is registered."""
    await _setup_only_entry(hass)
    entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
    assert entity
    assert entity.auto_start_stop_manager is None


async def test_removing_external_manager_and_reloading_clears_auto_start_stop_manager(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """Reloading without the external owner clears the auto-start/stop manager."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFeatureManagerFactory())
    entry = _over_climate_entry()

    try:
        await _setup_only_entry(hass, entry)
        await hass.async_block_till_done()
        delegated_entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
        assert delegated_entity
        assert isinstance(delegated_entity.auto_start_stop_manager, FakeExternalFeatureManager)

        api.unregister_feature_manager("auto_start_stop")
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

        reloaded_entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
        assert reloaded_entity
        assert reloaded_entity.auto_start_stop_manager is None
    finally:
        api.unregister_feature_manager("auto_start_stop")


async def test_external_feature_manager_refreshed_each_cycle(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """An external feature manager should be instantiated and refreshed on each cycle."""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    factory = FakeExternalFeatureManagerFactory()
    api.register_feature_manager(factory)

    try:
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="TheOverClimateMockName",
            unique_id="uniqueId",
            data={
                CONF_NAME: "TheOverClimateMockName",
                CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
                CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
                CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
                CONF_CYCLE_MIN: 5,
                CONF_TEMP_MIN: 15,
                CONF_TEMP_MAX: 30,
                "eco_temp": 17,
                "comfort_temp": 18,
                "boost_temp": 19,
                CONF_USE_WINDOW_FEATURE: False,
                CONF_USE_MOTION_FEATURE: False,
                CONF_USE_POWER_FEATURE: False,
                CONF_USE_PRESENCE_FEATURE: False,
                CONF_UNDERLYING_LIST: ["climate.mock_climate"],
                CONF_MINIMAL_ACTIVATION_DELAY: 30,
                CONF_MINIMAL_DEACTIVATION_DELAY: 0,
                CONF_SAFETY_DELAY_MIN: 5,
                CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            },
        )

        await create_and_register_mock_climate(
            hass=hass,
            unique_id="mock_climate",
            name="MockClimateName",
            fan_modes=["1", "2", "3", "auto"],
        )

        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.LOADED

        entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
        assert entity
        assert isinstance(entity, ThermostatOverClimate)

        # 1. The external manager has been instantiated and registered
        assert entity._external_managers.has_manager("fake_external_fm")
        assert len(entity._external_managers) == 1
        fake_manager: FakeExternalFeatureManager = list(entity._external_managers)[0]
        assert fake_manager in entity._managers
        assert fake_manager.post_init_calls >= 1

        tz = get_tz(hass)  # pylint: disable=invalid-name
        now: datetime = datetime.now(tz=tz)
        entity._set_now(now)

        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        await entity.async_set_preset_mode(VThermPreset.COMFORT)

        now = now + timedelta(minutes=1)
        entity._set_now(now)
        await send_temperature_change_event(entity, 18, now)
        await send_ext_temperature_change_event(entity, 5, now)

        assert entity.is_ready is True

        # 2. Each control cycle must refresh the external manager
        with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.set_fan_mode"):
            before = fake_manager.refresh_state_calls
            await entity.async_control_heating(force=True)
            assert fake_manager.refresh_state_calls == before + 1

            await entity.async_control_heating(force=True)
            assert fake_manager.refresh_state_calls == before + 2
    finally:
        api.unregister_feature_manager("fake_external_fm")


async def test_reload_only_entry_keeps_feature_manager(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """Reloading the only entry must keep the API and its feature manager registrations."""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeExternalFeatureManagerFactory())

    try:
        entry = await _setup_only_entry(hass)

        assert await hass.config_entries.async_reload(entry.entry_id)
        assert entry.state is ConfigEntryState.LOADED

        assert VersatileThermostatAPI.get_vtherm_api(hass) is api
        assert api.list_feature_managers() == ["fake_external_fm"]

        entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
        assert entity
        assert entity._external_managers.has_manager("fake_external_fm")
    finally:
        api.unregister_feature_manager("fake_external_fm")


async def test_reload_only_entry_keeps_prop_algorithm(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """Reloading the only entry must keep the API and its proportional algorithm registrations."""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    factory = FakeExternalPropFactory()
    api.register_prop_algorithm(factory)

    try:
        entry = await _setup_only_entry(hass)

        assert await hass.config_entries.async_reload(entry.entry_id)
        assert entry.state is ConfigEntryState.LOADED

        assert VersatileThermostatAPI.get_vtherm_api(hass) is api
        assert api.list_prop_algorithms() == ["fake_external_prop"]
        assert api.get_prop_algorithm("fake_external_prop") is factory
    finally:
        api.unregister_prop_algorithm("fake_external_prop")


async def test_update_only_entry_keeps_global_config(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """Updating the only entry must keep the parameters read from configuration.yaml."""

    expert_params = {
        "kp": 0.4,
        "ki": 0.08,
        "k_ext": 0.1,
        "offset_max": 5.0,
        "accumulated_error_threshold": 50.0,
        "overheat_protection": True,
    }
    short_ema_params = {"max_alpha": 0.6, "halflife_sec": 301.0, "precision": 3}
    safety_mode = {"check_outdoor_sensor": False}
    assert await async_setup_component(
        hass,
        DOMAIN,
        {
            DOMAIN: {
                "auto_regulation_expert": expert_params,
                "short_ema_params": short_ema_params,
                "safety_mode": safety_mode,
                "max_on_percent": 0.8,
            }
        },
    )

    entry = await _setup_only_entry(hass)

    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_EXPERT})
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    assert api.self_regulation_expert == expert_params
    assert api.short_ema_params == short_ema_params
    assert api.safety_mode == safety_mode
    assert api.max_on_percent == 0.8

    entity: ThermostatOverClimate = search_entity(hass, "climate.theoverclimatemockname", "climate")
    assert entity
    assert entity._regulation_algo.kp == 0.4
    assert entity._regulation_algo.ki == 0.08


async def test_unload_last_entry_without_plugin_removes_api(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event):
    """Without any plugin registration, unloading the last entry still removes the API."""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    assert not api.list_feature_managers()
    assert not api.list_prop_algorithms()

    entry = await _setup_only_entry(hass)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert DOMAIN not in hass.data


class _BlockingPropHandler:
    """External proportional handler whose data loading waits until it is released."""

    def __init__(self, release: asyncio.Event):
        self.release = release
        self.removed = False
        self.started = False

    def init_algorithm(self):
        """Nothing to build."""

    def on_scheduler_ready(self, scheduler):
        """The scheduler is not needed."""

    async def async_added_to_hass(self):
        """Load the data: waits for the release."""
        await self.release.wait()

    async def async_startup(self):
        """Record that the handler was started."""
        self.started = True

    def remove(self):
        """Record that the handler was removed."""
        self.removed = True


class _BlockingPropFactory:
    """Factory registered after the thermostat was built."""

    name = "late_external_prop"

    def __init__(self, handler: _BlockingPropHandler):
        self.handler = handler

    def create(self, thermostat):
        """Return the handler."""
        return self.handler


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_removal_while_the_late_handler_loads_stops_the_startup(
    hass: HomeAssistant, skip_hass_states_is_state, skip_send_event, fake_underlying_switch: MockSwitch
):
    """An entity removed while its late-registered handler loads must not start the handler or the managers."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheLatePropName",
        unique_id="latePropUniqueId",
        data={
            CONF_NAME: "TheLatePropName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            "eco_temp": 17,
            "comfort_temp": 18,
            "boost_temp": 19,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: "late_external_prop",
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_DEVICE_POWER: 200,
        },
    )
    entity = await create_thermostat(hass, entry, "climate.thelatepropname")
    assert entity._algo_handler is None

    release = asyncio.Event()
    handler = _BlockingPropHandler(release)
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_prop_algorithm(_BlockingPropFactory(handler))
    try:
        startup = hass.async_create_task(entity.async_startup(api.find_central_configuration()))
        await asyncio.sleep(0)
        assert not startup.done()

        assert await hass.config_entries.async_unload(entry.entry_id)
        assert handler.removed

        release.set()
        await startup

        assert not handler.started
        assert not entity._is_startup_done
    finally:
        api.unregister_prop_algorithm("late_external_prop")
