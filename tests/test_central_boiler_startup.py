# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

"""Test that the central boiler device stays in sync with VTherm across restarts and reloads"""
import logging

from datetime import timedelta
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, UnitOfPower
from homeassistant.core import CoreState, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.versatile_thermostat import async_setup, reload_all_vtherm
from custom_components.versatile_thermostat.feature_central_boiler_manager import FeatureCentralBoilerManager
from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .const import *  # pylint: disable=wildcard-import, unused-wildcard-import

BOILER_ENTITY = "climate.kitchen"
ACTIVATE = f"{BOILER_ENTITY}/climate.set_temperature/temperature:23"
DEACTIVATE = f"{BOILER_ENTITY}/climate.set_temperature/temperature:11"
POWER_THRESHOLD = 1500
MANAGER_MODULE = "custom_components.versatile_thermostat.feature_central_boiler_manager"


def _build_manager(
    hass: HomeAssistant,
    *,
    power: float | None = 0.0,
    nb_active: int | None = 0,
    delay: int = 0,
    keep_alive: int = 0,
    activate: str = ACTIVATE,
    deactivate: str = DEACTIVATE,
) -> FeatureCentralBoilerManager:
    """Build a ready manager whose demand comes from mocked sensors. The power threshold is 1500 W, the number threshold is disabled"""
    manager = FeatureCentralBoilerManager(hass, MagicMock(**{"get_central_boiler_decider.return_value": None}))
    manager._central_boiler_entity = MagicMock(entity_id="binary_sensor.central_boiler")
    manager.post_init(
        {
            CONF_CENTRAL_BOILER_ACTIVATION_SRV: activate,
            CONF_CENTRAL_BOILER_DEACTIVATION_SRV: deactivate,
            CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: delay,
            CONF_KEEP_ALIVE_BOILER_DELAY_SEC: keep_alive,
        }
    )
    manager._nb_active_device_number_entity = MagicMock(entity_id="sensor.nb", native_value=nb_active)
    manager._total_power_active_entity = MagicMock(entity_id="sensor.power", native_value=power, native_unit_of_measurement=UnitOfPower.WATT)
    manager._nb_active_device_threshold_number_entity = MagicMock(entity_id="number.nb", native_value=0)
    manager._total_power_active_threshold_number_entity = MagicMock(entity_id="number.power", native_value=POWER_THRESHOLD, native_unit_of_measurement=UnitOfPower.WATT)
    manager._is_ready = True
    return manager


def _set_demand(manager: FeatureCentralBoilerManager, power: float | None) -> None:
    """Change what the mocked demand sensors report"""
    manager._total_power_active_entity.native_value = power
    manager._nb_active_device_number_entity.native_value = 0 if power is not None else None


def _temperatures(calls) -> list:
    """The setpoints which have been sent to the boiler relay"""
    return [call.data["temperature"] for call in calls]


async def _fire_after(hass: HomeAssistant, seconds: int) -> None:
    """Move the time forward and let the timers run"""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds + 1))
    await hass.async_block_till_done()


async def _create_boiler_climate(
    hass: HomeAssistant,
    underlying_ids: list[str],
    *,
    name: str = "Boiler climate",
    participant: bool = True,
    extra_config: dict | None = None,
) -> BaseThermostat:
    """Create a real boiler participant without thermostat-side regulation."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=name,
        data={
            **MOCK_TH_OVER_CLIMATE_USER_CONFIG,
            **MOCK_TH_OVER_CLIMATE_MAIN_CONFIG,
            **MOCK_TH_OVER_CLIMATE_CENTRAL_MAIN_CONFIG,
            **MOCK_TH_OVER_CLIMATE_TYPE_NOT_REGULATED_CONFIG,
            **MOCK_DEFAULT_FEATURE_CONFIG,
            **MOCK_DEFAULT_CENTRAL_CONFIG,
            CONF_NAME: name,
            CONF_UNDERLYING_LIST: underlying_ids,
            CONF_USED_BY_CENTRAL_BOILER: participant,
            CONF_DEVICE_POWER: 1500,
            **(extra_config or {}),
        },
    )
    return await create_thermostat(hass, entry, "climate.boiler_climate")


def _publish_boiler_climate(
    hass: HomeAssistant,
    entity_id: str = "climate.mock_climate",
    *,
    state: str = HVACMode.HEAT,
    action: str = HVACAction.HEATING,
) -> None:
    """Publish device feedback while retaining its advertised capabilities."""
    previous = hass.states.get(entity_id)
    hass.states.async_set(
        entity_id, state,
        {
            **(previous.attributes if previous else {}),
            "hvac_action": action,
            "temperature": 23,
            "current_temperature": 10,
        },
    )


@pytest.fixture(name="late_boiler_climate")
async def late_boiler_climate_fixture(
    hass: HomeAssistant,
    init_central_config_with_boiler_fixture,
    fake_underlying_climate,
):
    """Start real boiler entities before a physical climate reports its state."""
    async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    async_mock_service(hass, CLIMATE_DOMAIN, "set_hvac_mode")
    hass.states.async_set(
        fake_underlying_climate.entity_id, STATE_UNAVAILABLE,
        hass.states.get(fake_underlying_climate.entity_id).attributes,
    )
    hass.states.async_set("sensor.mock_temp_sensor", "10")
    pump = MockSwitch(hass, "pompe_chaudiere", "Boiler pump")
    await register_mock_entity(hass, pump, SWITCH_DOMAIN)
    entity = await _create_boiler_climate(hass, [fake_underlying_climate.entity_id])
    manager = VersatileThermostatAPI.get_vtherm_api(hass).central_boiler_manager
    manager._set_nb_active_device_threshold(1)
    manager._set_total_power_active_threshold(0)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_temperature(temperature=23)
    await hass.async_block_till_done()
    try:
        yield entity, manager, pump
    finally:
        entity.remove_thermostat()
        manager.stop_listening()


@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("counter_listener", [False, True])
@pytest.mark.parametrize("starting", [False, True])
async def test_counter_updated_when_underlying_becomes_active_during_initialisation(
    hass: HomeAssistant, late_boiler_climate, counter_listener: bool, starting: bool,
):
    """The first usable heating state updates demand without a second device event."""
    entity, manager, pump = late_boiler_climate
    counter = manager.nb_device_active_for_boiler_entity
    if not counter_listener:
        counter.cancel_listening_nb_active()
    if starting:
        manager.notify_vtherms_starting()
    assert not entity.is_ready
    assert not entity.underlying_entities[0].is_initialized
    assert manager.is_on is False

    with (
        patch.object(manager, "call_service", wraps=manager.call_service) as commands,
        patch.object(counter, "async_write_ha_state", wraps=counter.async_write_ha_state) as writes,
    ):
        _publish_boiler_climate(hass)
        first_state = hass.states.get("climate.mock_climate")
        await hass.async_block_till_done()

        assert entity.is_ready
        assert entity.device_actives == ["climate.mock_climate"]
        assert counter.native_value == 1
        assert counter.active_device_ids == ["climate.mock_climate"]
        if starting:
            assert manager.is_on is False
            commands.assert_not_awaited()
            await manager.notify_vtherms_started()
            await hass.async_block_till_done()
        assert manager.is_on is True
        assert pump.is_on
        commands.assert_awaited_once_with(manager._service_activate)
        assert hass.states.get("climate.mock_climate") is first_state
        assert manager.total_power_active_for_boiler == 1500
        assert 1 <= writes.call_count <= 2


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_counter_updates_on_vtherm_state_change_when_ready(
    hass: HomeAssistant, late_boiler_climate,
):
    """A boiler-eligibility change refreshes demand even when observed activity is unchanged."""
    entity, manager, pump = late_boiler_climate
    _publish_boiler_climate(hass)
    await hass.async_block_till_done()
    assert entity.is_ready
    counter = manager.nb_device_active_for_boiler_entity
    power_sensor = manager._total_power_active_entity
    underlying_state = hass.states.get("climate.mock_climate")
    initial_state = hass.states.get(entity.entity_id)
    assert entity.device_actives == ["climate.mock_climate"]
    assert manager.nb_active_device_for_boiler == 1
    assert manager.total_power_active_for_boiler == 1500
    reported_mean_power = entity.power_manager.mean_cycle_power

    with (
        patch.object(
            type(entity),
            "devices_calling_for_boiler",
            new_callable=PropertyMock,
            return_value=[],
        ) as eligible,
        patch.object(counter, "async_write_ha_state", wraps=counter.async_write_ha_state) as writes,
        patch.object(manager, "call_service", wraps=manager.call_service) as commands,
    ):
        entity.update_custom_attributes()
        entity.async_write_ha_state()
        await hass.async_block_till_done()

        assert counter.native_value == 0
        assert counter.active_device_ids == []
        assert power_sensor.native_value == 0
        assert power_sensor.active_device_ids == []
        assert entity.device_actives == ["climate.mock_climate"]
        assert entity.power_manager.mean_cycle_power == reported_mean_power
        assert not pump.is_on
        writes.assert_called_once()
        commands.assert_awaited_once_with(manager._service_deactivate)
        current_state = hass.states.get(entity.entity_id)
        assert current_state.state == initial_state.state
        assert current_state.attributes["hvac_action"] == initial_state.attributes["hvac_action"]

        writes.reset_mock()
        commands.reset_mock()
        await entity.async_set_temperature(temperature=22)
        await hass.async_block_till_done()
        writes.assert_not_called()
        commands.assert_not_awaited()

        eligible.return_value = ["climate.mock_climate"]
        entity.update_custom_attributes()
        entity.async_write_ha_state()
        await hass.async_block_till_done()
        assert counter.native_value == 1
        assert power_sensor.native_value == 1500
        assert power_sensor.active_device_ids == ["climate.mock_climate"]
        assert entity.device_actives == ["climate.mock_climate"]
        writes.assert_called_once()
        commands.assert_awaited_once_with(manager._service_activate)
        assert hass.states.get("climate.mock_climate") is underlying_state
        assert manager.total_power_active_for_boiler == 1500


@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("cancel_demand", [False, True])
async def test_delayed_activation_after_underlying_initialisation(
    hass: HomeAssistant, late_boiler_climate, cancel_demand: bool,
):
    """Initial device feedback uses the configured delay and demand recheck."""
    entity, manager, pump = late_boiler_climate
    manager.post_init({**FULL_CENTRAL_CONFIG_WITH_BOILER, CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: 120})
    with (
        patch.object(manager, "call_service", wraps=manager.call_service) as commands,
        patch(f"{MANAGER_MODULE}.async_call_later", wraps=async_call_later) as timers,
    ):
        _publish_boiler_climate(hass)
        await hass.async_block_till_done()
        assert manager.nb_active_device_for_boiler == 1
        assert not pump.is_on
        handle = manager._call_later_handle
        assert handle is not None
        timers.assert_called_once()
        commands.assert_not_awaited()

        await entity.init_underlyings_completed()
        await entity.init_underlyings_completed()
        await hass.async_block_till_done()
        assert manager._call_later_handle is handle
        timers.assert_called_once()
        await _fire_after(hass, 60)
        assert not pump.is_on

        if cancel_demand:
            _publish_boiler_climate(hass, action=HVACAction.IDLE)
            await hass.async_block_till_done()
            assert manager.nb_active_device_for_boiler == 0

        await _fire_after(hass, 120)
        assert pump.is_on is not cancel_demand
        assert manager._call_later_handle is None
        if cancel_demand:
            commands.assert_not_awaited()
        else:
            commands.assert_awaited_once_with(manager._service_activate)


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_no_recalculation_when_vtherm_not_ready(
    hass: HomeAssistant, late_boiler_climate,
):
    """An incomplete thermostat cannot refresh the boiler counter."""
    entity, manager, _ = late_boiler_climate
    counter = manager.nb_device_active_for_boiler_entity
    previous = counter.native_value
    with patch.object(counter, "calculate_nb_active_devices", wraps=counter.calculate_nb_active_devices) as calculate:
        await entity.init_underlyings_completed()
        await hass.async_block_till_done()
        calculate.assert_not_awaited()
        assert counter.native_value == previous


@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("missing", ["api", "manager", "sensor"])
async def test_initial_counter_refresh_with_missing_component(
    hass: HomeAssistant, late_boiler_climate, missing: str,
):
    """Partial startup safely skips a missing API, boiler manager or counter."""
    entity, manager, _ = late_boiler_climate
    counter = manager.nb_device_active_for_boiler_entity
    api = None if missing == "api" else MagicMock(
        central_boiler_manager=None if missing == "manager" else MagicMock(nb_device_active_for_boiler_entity=None)
    )
    with (
        patch.object(VersatileThermostatAPI, "get_vtherm_api", return_value=api),
        patch.object(counter, "calculate_nb_active_devices", wraps=counter.calculate_nb_active_devices) as calculate,
    ):
        await entity._refresh_central_boiler_active_devices()
        calculate.assert_not_awaited()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_initialisation_of_nonparticipant_does_not_refresh_counter(
    hass: HomeAssistant, late_boiler_climate,
):
    """A thermostat outside the participant list cannot drive the counter."""
    entity, manager, pump = late_boiler_climate
    counter = manager.nb_device_active_for_boiler_entity
    with patch.object(type(entity), "is_used_by_central_boiler", new_callable=PropertyMock, return_value=False):
        await manager.reload_central_boiler_entities_list()
        previous = counter.native_value
        with patch.object(counter, "calculate_nb_active_devices", wraps=counter.calculate_nb_active_devices) as calculate:
            _publish_boiler_climate(hass)
            await hass.async_block_till_done()
            assert entity.is_ready
            await entity.init_underlyings_completed()
            calculate.assert_not_awaited()
            assert counter.native_value == previous
            assert not pump.is_on


@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("offline_state", [STATE_UNKNOWN, STATE_UNAVAILABLE])
async def test_counter_excludes_only_offline_devices(
    hass: HomeAssistant, late_boiler_climate, offline_state: str,
):
    """Unknown participants do not mask the demand of an initialized one."""
    _, manager, pump = late_boiler_climate
    hass.states.async_set("climate.offline", offline_state)
    offline = await _create_boiler_climate(hass, ["climate.offline"], name="Offline climate")
    try:
        _publish_boiler_climate(hass)
        await hass.async_block_till_done()
        counter = manager.nb_device_active_for_boiler_entity
        assert counter.native_value == 1
        assert counter.active_device_ids == ["climate.mock_climate"]
        assert not offline.is_ready
        assert pump.is_on
    finally:
        offline.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_counter_refreshed_after_single_entry_reload(
    hass: HomeAssistant, late_boiler_climate,
):
    """A reloaded entry binds the counter to its replacement thermostat."""
    entity, manager, pump = late_boiler_climate
    _publish_boiler_climate(hass)
    await hass.async_block_till_done()
    initial_state = hass.states.get("climate.mock_climate")
    replacement = None
    try:
        with patch.object(manager, "notify_vtherms_started", wraps=manager.notify_vtherms_started) as notify:
            assert await hass.config_entries.async_reload(entity.unique_id)
            await hass.async_block_till_done()
            replacement = search_entity(hass, entity.entity_id, CLIMATE_DOMAIN)
            assert replacement is not entity
            assert replacement.is_ready
            counter = manager.nb_device_active_for_boiler_entity
            assert counter._entities == [replacement]
            assert counter.native_value == 1
            assert counter.active_device_ids == ["climate.mock_climate"]
            assert pump.is_on
            assert hass.states.get("climate.mock_climate") is initial_state
            notify.assert_not_awaited()
    finally:
        if replacement is not None:
            replacement.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_counter_listener_rearmed_for_current_participants(
    hass: HomeAssistant, late_boiler_climate,
):
    """Reloading membership cancels old subscriptions and tracks added VTherms."""
    entity, manager, _ = late_boiler_climate
    _publish_boiler_climate(hass)
    await hass.async_block_till_done()
    hass.states.async_set(
        "climate.added", HVACMode.HEAT,
        hass.states.get("climate.mock_climate").attributes,
    )
    added = await _create_boiler_climate(hass, ["climate.added"], name="Added climate")
    replacement = None
    try:
        await added.async_set_hvac_mode(VThermHvacMode_HEAT)
        await hass.async_block_till_done()
        counter = manager.nb_device_active_for_boiler_entity
        assert counter._entities == [entity, added]
        assert counter.native_value == 2
        entry = hass.config_entries.async_get_entry(entity.unique_id)
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_USED_BY_CENTRAL_BOILER: False})
        await hass.async_block_till_done()
        replacement = search_entity(hass, entity.entity_id, CLIMATE_DOMAIN)
        assert replacement is not entity
        assert counter._entities == [added]
        assert counter.native_value == 1
        assert counter.active_device_ids == ["climate.added"]

        cancellations = []

        def track_participants(*args, **kwargs):
            """Observe cancellation without replacing the sensor's handle slot."""
            cancel = MagicMock(wraps=async_track_state_change_event(*args, **kwargs))
            cancellations.append(cancel)
            return cancel

        with patch.object(counter, "calculate_nb_active_devices", wraps=counter.calculate_nb_active_devices) as calculate:
            with patch(
                "custom_components.versatile_thermostat.sensor.async_track_state_change_event",
                side_effect=track_participants,
            ) as track:
                await counter.listen_vtherms_entities()
                await counter.listen_vtherms_entities()
                assert track.call_count == 2
                assert all(call.args[1] == [added.entity_id] for call in track.call_args_list)
                cancellations[0].assert_called_once()
                cancellations[1].assert_not_called()

            calculate.reset_mock()
            _publish_boiler_climate(hass, action=HVACAction.IDLE)
            await hass.async_block_till_done()
            calculate.assert_not_awaited()
            assert counter.native_value == 1

            published = []

            @callback
            def capture_event(event: Event) -> None:
                published.append(event)

            cancel_tracking = async_track_state_change_event(hass, [added.entity_id], capture_event)
            try:
                with patch.object(counter, "async_write_ha_state", wraps=counter.async_write_ha_state) as writes:
                    _publish_boiler_climate(hass, "climate.added", action=HVACAction.IDLE)
                    await hass.async_block_till_done()
                    events = [call.args[0] for call in calculate.await_args_list if call.args[0] is not None]
                    assert events == published
                    assert 1 <= len(events) <= 2
                    assert calculate.await_count <= 3
                    assert writes.call_count <= 2
            finally:
                cancel_tracking()
            assert counter.native_value == 0
            assert counter.active_device_ids == []
    finally:
        added.remove_thermostat()
        if replacement is not None:
            replacement.remove_thermostat()


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_counter_listener_released_on_removal(
    hass: HomeAssistant, late_boiler_climate,
):
    """Removing the sensor releases the latest listener exactly once."""
    entity, manager, _ = late_boiler_climate
    _publish_boiler_climate(hass)
    await hass.async_block_till_done()
    counter = manager.nb_device_active_for_boiler_entity
    with patch.object(counter, "calculate_nb_active_devices", wraps=counter.calculate_nb_active_devices) as calculate:
        await counter.listen_vtherms_entities()
        calculate.reset_mock()
        with patch.object(counter, "_cancel_listener_nb_active", wraps=counter._cancel_listener_nb_active) as cancel:
            await counter.async_remove()
            assert counter._cancel_listener_nb_active is None
            await counter.async_will_remove_from_hass()
            cancel.assert_called_once()
        with patch.object(type(entity), "device_actives", new_callable=PropertyMock, return_value=[]):
            entity.update_custom_attributes()
            entity.async_write_ha_state()
            await hass.async_block_till_done()
        calculate.assert_not_awaited()


@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("delay", [0, 120])
async def test_valve_regulation_repeated_completions_are_idempotent(
    hass: HomeAssistant,
    init_central_config_with_boiler_fixture,
    fake_underlying_climate,
    fake_opening_degree,
    delay: int,
):
    """Repeated valve readiness keeps one demand, one command and one timer."""
    async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    async_mock_service(hass, CLIMATE_DOMAIN, "set_hvac_mode")
    hass.states.async_set(
        fake_underlying_climate.entity_id, STATE_UNAVAILABLE,
        hass.states.get(fake_underlying_climate.entity_id).attributes,
    )
    hass.states.async_set("sensor.mock_temp_sensor", "10")
    pump = MockSwitch(hass, "pompe_chaudiere", "Boiler pump")
    await register_mock_entity(hass, pump, SWITCH_DOMAIN)
    entity = await _create_boiler_climate(
        hass, [fake_underlying_climate.entity_id],
        extra_config={
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_OPENING_DEGREE_LIST: [fake_opening_degree.entity_id],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0,
        },
    )
    manager = VersatileThermostatAPI.get_vtherm_api(hass).central_boiler_manager
    manager.post_init({**FULL_CENTRAL_CONFIG_WITH_BOILER, CONF_CENTRAL_BOILER_ACTIVATION_DELAY_SEC: delay})
    manager._set_nb_active_device_threshold(1)
    manager._set_total_power_active_threshold(0)
    try:
        assert entity.have_valve_regulation
        assert not entity.is_ready
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        await entity.async_set_temperature(temperature=23)
        with (
            patch.object(manager, "call_service", wraps=manager.call_service) as commands,
            patch(f"{MANAGER_MODULE}.async_call_later", wraps=async_call_later) as timers,
        ):
            _publish_boiler_climate(hass)
            await hass.async_block_till_done()
            assert entity.is_ready
            counter = manager.nb_device_active_for_boiler_entity
            assert counter.native_value == 1
            assert counter.active_device_ids == [fake_opening_degree.entity_id]
            handle = manager._call_later_handle
            for underlying in entity.all_underlying_entities:
                await entity.init_underlyings_completed(underlying.entity_id)
            await hass.async_block_till_done()
            assert counter.native_value == 1
            assert counter.active_device_ids == [fake_opening_degree.entity_id]
            assert manager._call_later_handle is handle
            if delay:
                timers.assert_called_once()
                commands.assert_not_awaited()
                await _fire_after(hass, delay)
            else:
                timers.assert_not_called()
            assert pump.is_on
            commands.assert_awaited_once_with(manager._service_activate)
            await entity.init_underlyings_completed()
            await hass.async_block_till_done()
            commands.assert_awaited_once()
            assert manager._call_later_handle is None
    finally:
        entity.remove_thermostat()
        manager.stop_listening()


async def test_boiler_entity_missing_defers_deactivate_until_it_appears(hass: HomeAssistant):
    """A missing boiler entity means no call and no recorded state. The deactivate is sent when the entity appears, with the demand unchanged"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    manager = _build_manager(hass)

    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()

    assert calls == []
    assert manager.is_on is None
    assert manager._last_activated_service is None

    hass.states.async_set(BOILER_ENTITY, "heat")
    await hass.async_block_till_done()

    assert _temperatures(calls) == ["11"]
    assert manager.is_on is False
    assert manager._last_activated_service is None  # keep-alive is disabled

    # the retry is done: other states of the boiler entity do not send anything more
    hass.states.async_set(BOILER_ENTITY, "off")
    await hass.async_block_till_done()
    assert len(calls) == 1


@pytest.mark.parametrize(
    "power, nb_active",
    [
        # the sensors have never been calculated
        (None, None),
        # only one of the sensors have been calculated
        (0.0, None),
        (None, 0),
    ],
)
async def test_boiler_entity_present_but_demand_not_populated_sends_nothing(hass: HomeAssistant, power, nb_active):
    """With the boiler entity available, no deactivate is sent while the demand is not known"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=power, nb_active=nb_active)

    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()

    assert calls == []
    assert manager.is_on is None


async def test_zero_before_vtherms_have_started_sends_nothing(hass: HomeAssistant):
    """At startup the sensors are calculated before the VTherms start: their 0 is decided only once the links are initialized"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=0.0, nb_active=0)
    manager.notify_vtherms_starting()

    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert calls == []
    assert manager.is_on is None

    await manager.notify_vtherms_started()
    await hass.async_block_till_done()
    assert _temperatures(calls) == ["11"]
    assert manager.is_on is False

    # a second notification does nothing
    await manager.notify_vtherms_started()
    await hass.async_block_till_done()
    assert len(calls) == 1


async def test_reload_with_boiler_needed_sends_no_off(hass: HomeAssistant):
    """A reload keeps the manager and is_on=True. The new sensors must not turn the boiler off before the real demand is read"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=1620.0, keep_alive=60)
    manager._is_on = True

    # the reload
    manager.post_init(
        {
            CONF_CENTRAL_BOILER_ACTIVATION_SRV: ACTIVATE,
            CONF_CENTRAL_BOILER_DEACTIVATION_SRV: DEACTIVATE,
            CONF_KEEP_ALIVE_BOILER_DELAY_SEC: 60,
        }
    )
    _set_demand(manager, None)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert calls == []
    assert manager.is_on is True

    # the real demand is read
    _set_demand(manager, 1620.0)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert calls == []
    assert manager.is_on is True

    # keep-alive still has the running command to send
    await manager._keep_alive_boiler(None)
    await hass.async_block_till_done()
    assert _temperatures(calls) == ["23"]


async def test_reload_with_changed_services_resends_the_state(hass: HomeAssistant):
    """If the reload changes the commands, the new device has never been commanded: the state is sent again"""
    calls = async_mock_service(hass, SWITCH_DOMAIN, "turn_on")
    hass.states.async_set("switch.new_boiler", "off")
    manager = _build_manager(hass, power=1620.0)
    manager._is_on = True

    manager.post_init(
        {
            CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.new_boiler/switch.turn_on",
            CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.new_boiler/switch.turn_off",
        }
    )
    assert manager.is_on is None

    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()

    assert len(calls) == 1
    assert manager.is_on is True


async def test_demand_above_threshold_after_restart_activates_after_delay(hass: HomeAssistant):
    """The unknown demand is skipped, then the normal delayed activation takes place"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "off")
    manager = _build_manager(hass, power=None, nb_active=None, delay=120)

    await manager.calculate_central_boiler_state(None)
    assert manager._call_later_handle is None

    _set_demand(manager, 1620.0)
    await manager.calculate_central_boiler_state(None)
    assert manager._call_later_handle is not None
    assert calls == []
    assert manager.is_on is None

    await _fire_after(hass, 120)

    assert _temperatures(calls) == ["23"]
    assert manager.is_on is True
    assert manager._call_later_handle is None


async def test_boiler_entity_unavailable_when_delayed_activation_fires_is_retried(hass: HomeAssistant):
    """The activation is kept when the delay ends with an unavailable boiler entity, and is sent as soon as the entity is back"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=1620.0, delay=120, keep_alive=60)

    await manager.calculate_central_boiler_state(None)
    hass.states.async_set(BOILER_ENTITY, "unavailable")
    await _fire_after(hass, 120)

    assert calls == []
    assert manager.is_on is None
    assert manager._last_activated_service is None
    assert manager._call_later_handle is None

    # still unavailable: a new calculation sends nothing and does not restart the delay
    await manager.calculate_central_boiler_state(None)
    assert calls == []
    assert manager._call_later_handle is None

    with patch(f"{MANAGER_MODULE}.send_vtherm_event") as mock_event:
        hass.states.async_set(BOILER_ENTITY, "heat")
        await hass.async_block_till_done()

    assert _temperatures(calls) == ["23"]
    assert manager.is_on is True
    assert manager._last_activated_service == manager._service_activate
    assert manager._call_later_handle is None
    mock_event.assert_called_once()
    assert mock_event.call_args.kwargs["data"] == {"central_boiler": True}


async def test_activation_on_unavailable_boiler_entity_without_delay_is_retried(hass: HomeAssistant):
    """The same retry applies to an immediate activation"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "unavailable")
    manager = _build_manager(hass, power=1620.0)
    manager._is_on = False

    await manager.calculate_central_boiler_state(None)
    assert calls == []
    assert manager.is_on is False

    hass.states.async_set(BOILER_ENTITY, "heat")
    await hass.async_block_till_done()

    assert _temperatures(calls) == ["23"]
    assert manager.is_on is True


async def test_demand_change_during_outage_restarts_the_activation_delay(hass: HomeAssistant):
    """A demand that drops during the outage cancels the retry: when it returns, the delay applies again"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "unavailable")
    manager = _build_manager(hass, power=1620.0, delay=120)
    manager._is_on = False

    await manager.calculate_central_boiler_state(None)
    await _fire_after(hass, 120)
    assert calls == []

    # the demand drops: is_on=False is already right, nothing is pending anymore
    _set_demand(manager, 100.0)
    await manager.calculate_central_boiler_state(None)
    assert manager._cancel_boiler_command_entity_listener is None

    hass.states.async_set(BOILER_ENTITY, "heat")
    await hass.async_block_till_done()
    assert calls == []
    assert manager.is_on is False

    # the demand comes back: it is a new activation
    _set_demand(manager, 1620.0)
    await manager.calculate_central_boiler_state(None)
    assert calls == []
    assert manager._call_later_handle is not None

    await _fire_after(hass, 120)
    assert _temperatures(calls) == ["23"]


async def test_boiler_entity_listener_is_neither_duplicated_nor_leaked(hass: HomeAssistant):
    """Only one listener exists while a command is pending, and it is removed by stop_listening"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    manager = _build_manager(hass)
    cancel = MagicMock()

    with patch(f"{MANAGER_MODULE}.async_track_state_change_event", return_value=cancel) as mock_track:
        await manager.calculate_central_boiler_state(None)
        await manager.calculate_central_boiler_state(None)
        mock_track.assert_called_once()
        assert mock_track.call_args.args[1] == [BOILER_ENTITY]
        cancel.assert_not_called()

        manager.stop_listening()
        cancel.assert_called_once()
        assert manager._cancel_boiler_command_entity_listener is None

        # stop_listening is idempotent
        manager.stop_listening()
        cancel.assert_called_once()

    # with a real listener: nothing is sent after the cleanup
    await manager.calculate_central_boiler_state(None)
    manager.stop_listening()
    hass.states.async_set(BOILER_ENTITY, "heat")
    await hass.async_block_till_done()
    assert calls == []
    assert manager.is_on is None


async def test_unloading_the_central_config_removes_the_boiler_entity_listener(hass: HomeAssistant, init_central_config_with_boiler_fixture):
    """Unloading the central configuration stops the pending retry"""
    manager = VersatileThermostatAPI.get_vtherm_api(hass).central_boiler_manager
    # switch.pompe_chaudiere is not registered in this test
    await hass.async_block_till_done()
    assert manager._cancel_boiler_command_entity_listener is not None

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.config_entries.async_unload(entry.entry_id)

    assert manager._cancel_boiler_command_entity_listener is None


async def test_unset_service_is_not_blocked(hass: HomeAssistant):
    """With no deactivation service configured there is nothing to deliver: the state is recorded as before"""
    hass.states.async_set("switch.boiler", "off")
    manager = _build_manager(hass, activate="switch.boiler/switch.turn_on", deactivate=None)

    await manager.calculate_central_boiler_state(None)

    assert manager._service_deactivate == {}
    assert manager.is_on is False
    assert manager._cancel_boiler_command_entity_listener is None


async def test_normal_transitions_and_keep_alive_are_unchanged(hass: HomeAssistant):
    """on / off transitions, the or logic of thresholds, and the keep-alive once running"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=0.0, keep_alive=60)

    # off
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert _temperatures(calls) == ["11"]
    assert manager.is_on is False
    assert manager._last_activated_service == manager._service_deactivate

    # no change, no command
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert len(calls) == 1

    # keep-alive resends the last command
    await manager._keep_alive_boiler(None)
    await hass.async_block_till_done()
    assert _temperatures(calls) == ["11", "11"]

    # on, by the power threshold
    _set_demand(manager, 1620.0)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert _temperatures(calls) == ["11", "11", "23"]
    assert manager.is_on is True
    assert manager._last_activated_service == manager._service_activate

    await manager._keep_alive_boiler(None)
    await hass.async_block_till_done()
    assert _temperatures(calls)[-1] == "23"

    # off again
    _set_demand(manager, 100.0)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert _temperatures(calls)[-1] == "11"
    assert manager.is_on is False

    # on, by the number of active devices only (or logic)
    manager._nb_active_device_threshold_number_entity.native_value = 1
    manager._nb_active_device_number_entity.native_value = 1
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert _temperatures(calls)[-1] == "23"
    assert manager.is_on is True


async def test_demand_drop_still_cancels_a_pending_activation(hass: HomeAssistant):
    """A pending activation is cancelled by a demand drop and the deactivate is sent as before"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=1620.0, delay=120)

    await manager.calculate_central_boiler_state(None)
    assert manager._call_later_handle is not None

    _set_demand(manager, 100.0)
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()

    assert manager._call_later_handle is None
    assert _temperatures(calls) == ["11"]
    assert manager.is_on is False

    await _fire_after(hass, 120)
    assert len(calls) == 1


async def test_event_log_shows_the_total_power_values(hass: HomeAssistant, caplog):
    """The second part of the event log was not an f-string"""
    async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=0.0)
    with caplog.at_level(logging.INFO):
        await manager.calculate_central_boiler_state(None)
        assert f"total_power= 0.0/{POWER_THRESHOLD}" in caplog.text

        _set_demand(manager, 1620.0)
        await manager.calculate_central_boiler_state(None)
        assert f"total_power= 1620.0/{POWER_THRESHOLD}" in caplog.text

    assert "{self." not in caplog.text


async def _create_heating_vtherm(hass: HomeAssistant, fake_underlying_switch):
    """Create a real VTherm which needs the boiler"""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverSwitchMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 7,
            CONF_TEMP_MAX: 18,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: [fake_underlying_switch.entity_id],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_INVERSE_SWITCH: False,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.1,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_TPI_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USED_BY_CENTRAL_BOILER: True,
            CONF_DEVICE_POWER: 1500,
        },
    )
    return await create_thermostat(hass, entry, "climate.theoverswitchmockname", temps=default_temperatures)


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("reload_all", [False, True])
async def test_real_reload_with_boiler_needed_sends_no_off(hass: HomeAssistant, init_central_config_with_boiler_fixture, fake_underlying_switch, reload_all):
    """With real entities, reloading the central config while the boiler is needed never sends an off"""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    manager = api.central_boiler_manager

    # The temperature that the reloaded VTherm will read
    hass.states.async_set("sensor.mock_temp_sensor", "10")
    hass.states.async_set("sensor.mock_ext_temp_sensor", "5")

    pump = MockSwitch(hass, "pompe_chaudiere", "SwitchPompeChaudiere")
    await register_mock_entity(hass, pump, SWITCH_DOMAIN)
    await hass.async_block_till_done()

    entity = await _create_heating_vtherm(hass, fake_underlying_switch)
    manager._set_total_power_active_threshold(100)
    # set_native_value does not write the state: without this, no value could be restored by the reload
    manager._total_power_active_threshold_number_entity.async_write_ha_state()
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.BOOST)
    await send_temperature_change_event(entity, 10, dt_util.now())
    await wait_for_local_condition(lambda: manager.is_on is True)
    assert pump.is_on
    assert hass.states.get("binary_sensor.central_configuration_central_boiler").state == STATE_ON

    central_entry = next(entry for entry in hass.config_entries.async_entries(DOMAIN) if entry.data.get(CONF_THERMOSTAT_TYPE) == CONF_THERMOSTAT_CENTRAL_CONFIG)

    real_init_vtherm_links = api.init_vtherm_links
    starting_during_reload = []

    async def calculate_then_init_vtherm_links(entry_id=None):
        """On a real system, the calculation started by the registration of the entities runs before the links are initialized"""
        starting_during_reload.append(manager._vtherms_starting)
        await manager.calculate_central_boiler_state(None)
        await real_init_vtherm_links(entry_id)

    with (
        patch.object(api, "init_vtherm_links", side_effect=calculate_then_init_vtherm_links),
        patch.object(manager, "call_service", wraps=manager.call_service) as spy,
    ):
        if reload_all:
            await reload_all_vtherm(hass)
        else:
            await hass.config_entries.async_reload(central_entry.entry_id)
        await hass.async_block_till_done()

        assert manager.total_power_active_for_boiler_threshold == 100
        entity = search_entity(hass, "climate.theoverswitchmockname", CLIMATE_DOMAIN)
        await wait_for_local_condition(lambda: entity.is_ready is True)
        await hass.async_block_till_done()

        for call in spy.call_args_list:
            assert call.args[0] != manager._service_deactivate, f"the boiler has been turned off during the reload: {spy.call_args_list}"

    assert starting_during_reload
    assert all(starting_during_reload) is reload_all
    assert manager._vtherms_starting is False
    assert manager.is_on is True
    assert hass.states.get("binary_sensor.central_configuration_central_boiler").state == STATE_ON
    entity.remove_thermostat()


async def test_boiler_state_is_decided_when_vtherms_have_started(hass: HomeAssistant):
    """While VTherms are being reloaded a low demand is only a partial one. The decision is taken when they have all started"""
    calls = async_mock_service(hass, CLIMATE_DOMAIN, "set_temperature")
    hass.states.async_set(BOILER_ENTITY, "heat")
    manager = _build_manager(hass, power=100.0)
    manager._is_on = True

    manager.notify_vtherms_starting()
    await manager.calculate_central_boiler_state(None)
    await hass.async_block_till_done()
    assert calls == []
    assert manager.is_on is True

    # the other VTherms are back: the boiler is needed and nothing has to be sent
    _set_demand(manager, 1620.0)
    await manager.notify_vtherms_started()
    await hass.async_block_till_done()
    assert calls == []
    assert manager.is_on is True

    # the same with a demand which is really low
    manager.notify_vtherms_starting()
    _set_demand(manager, 100.0)
    await manager.notify_vtherms_started()
    await hass.async_block_till_done()
    assert _temperatures(calls) == ["11"]
    assert manager.is_on is False


async def test_init_vtherm_links_notifies_vtherms_started(hass: HomeAssistant, init_central_config_with_boiler_fixture):
    """Only the initialization of all the VTherms notifies that they have started, not the one of a single entry"""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    manager = api.central_boiler_manager
    manager.notify_vtherms_starting()

    with patch.object(manager, "calculate_central_boiler_state") as mock_calculate:
        await api.init_vtherm_links("some_entry_id")
        assert manager._vtherms_starting is True
        mock_calculate.assert_not_called()

        await api.init_vtherm_links()
        assert manager._vtherms_starting is False
        mock_calculate.assert_called()


async def test_ha_startup_waits_for_vtherm_links_to_be_initialized(hass: HomeAssistant):
    """While HA starts, VT does not decide the boiler state. HA started initializes the links, which notifies that the VTherms have started"""
    hass.set_state(CoreState.starting)
    with patch("custom_components.versatile_thermostat.async_register_log_download_endpoint"):
        assert await async_setup(hass, {})

    manager = VersatileThermostatAPI.get_vtherm_api(hass).central_boiler_manager
    assert manager._vtherms_starting is True

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()

    assert manager._vtherms_starting is False


async def test_setup_when_ha_is_running_does_not_keep_waiting(hass: HomeAssistant):
    """Installing the integration while HA runs initializes the links immediately"""
    with patch("custom_components.versatile_thermostat.async_register_log_download_endpoint"):
        assert await async_setup(hass, {})

    assert VersatileThermostatAPI.get_vtherm_api(hass).central_boiler_manager._vtherms_starting is False
