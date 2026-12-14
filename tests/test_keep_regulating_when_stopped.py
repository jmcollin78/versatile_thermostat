# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

"""Test that an over_climate VTherm stopped by auto-start/stop keeps its regulation calculated (not sent)
when the owner of the auto_start_stop slot asks for it."""

from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.components.climate import HVACMode

from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat.base_manager import BaseFeatureManager
from custom_components.versatile_thermostat.commons import round_to_nearest
from custom_components.versatile_thermostat.thermostat_climate import ThermostatOverClimate
from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import


class FakeAutoStartStopManager(BaseFeatureManager):
    """A plugin manager owning the auto_start_stop slot. The test sets `want_stop`;
    the next refresh_state applies it, as a real plugin would on its own decision."""

    def __init__(self, thermostat, keep_regulating: bool) -> None:
        super().__init__(thermostat, thermostat.hass, "fake_auto_start_stop")
        self.want_stop = False
        self._stopped = False
        self._keep_regulating = keep_regulating

    def post_init(self, entry_infos) -> None:
        """Nothing to initialize"""

    async def start_listening(self, force: bool = False) -> None:
        """Nothing to listen"""

    async def refresh_state(self) -> bool:
        self._stopped = self.want_stop
        return self._stopped

    async def refresh_and_update_if_changed(self) -> bool:
        return False

    def reset_switch_delay(self) -> None:
        """Nothing to reset"""

    @property
    def is_auto_stop_detected(self) -> bool:
        return self._stopped

    @property
    def stop_mode(self) -> VThermHvacMode:
        return VThermHvacMode_OFF

    @property
    def keep_regulating_when_stopped(self) -> bool:
        return self._keep_regulating

    @property
    def is_configured(self) -> bool:
        return True

    @property
    def is_detected(self) -> bool:
        return self._stopped


class FakeAutoStartStopFactory:
    """Registers the fake manager under the stable name of the auto-start/stop slot"""

    name = CONF_AUTO_START_STOP_STABLE_NAME

    def __init__(self, keep_regulating: bool) -> None:
        self._keep_regulating = keep_regulating

    def supports(self, thermostat) -> bool:
        return getattr(thermostat, "is_over_climate", False)

    def create(self, thermostat) -> FakeAutoStartStopManager:
        return FakeAutoStartStopManager(thermostat, self._keep_regulating)


def _set_temperature_calls(mock_service_call: MagicMock) -> list:
    """Return the climate.set_temperature service calls"""
    return [c for c in mock_service_call.call_args_list if len(c.args) >= 2 and c.args[1] == "set_temperature"]


async def _start_heating(hass: HomeAssistant, now: datetime):
    """Create a heating over_climate VTherm regulated with the device temperature (offset 20 - 15 = 5)"""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_CONFIG_USE_DEVICE_TEMP | {CONF_AUTO_REGULATION_DTEMP: 0.5},
    )
    fake_underlying_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {})
    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert entity
    manager: FakeAutoStartStopManager = entity.get_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)
    assert isinstance(manager, FakeAutoStartStopManager)
    assert entity.auto_start_stop_manager is manager

    entity._set_now(now)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_temperature(temperature=18)
    fake_underlying_climate.set_current_temperature(20)
    await send_ext_temperature_change_event(entity, 9, now)
    await send_temperature_change_event(entity, 15, now)
    await entity.async_control_heating(force=True)
    assert entity.vtherm_hvac_mode == VThermHvacMode_HEAT
    assert fake_underlying_climate.hvac_mode == HVACMode.HEAT
    return entity, manager, fake_underlying_climate


async def _stop(entity: ThermostatOverClimate, manager: FakeAutoStartStopManager, fake_underlying_climate):
    """The plugin decides to stop; the next cycle turns the VTherm off"""
    manager.want_stop = True
    await entity.async_control_heating(force=True)
    assert entity.vtherm_hvac_mode == VThermHvacMode_OFF
    assert entity.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP
    await wait_for_local_condition(lambda: fake_underlying_climate.hvac_mode == HVACMode.OFF)


async def test_keep_regulating_when_stopped(hass: HomeAssistant, skip_send_event):
    """Stopped by the slot owner with keep_regulating_when_stopped: the regulation is calculated
    but not sent, and the restart sends the up-to-date target"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory(keep_regulating=True))

    try:
        now: datetime = datetime.now(tz=get_tz(hass))
        entity, manager, fake_underlying_climate = await _start_heating(hass, now)
        regulated_before = entity.regulated_target_temp

        await _stop(entity, manager, fake_underlying_climate)
        assert entity.keeps_regulating_when_stopped is True

        # The room cools down: the regulation goes on, nothing is sent
        now = now + timedelta(minutes=10)
        entity._set_now(now)
        with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
            await send_temperature_change_event(entity, 14, now)
            await entity.async_control_heating(force=True)
            assert _set_temperature_calls(mock_service_call) == []
        assert entity.regulated_target_temp > regulated_before
        regulated_while_stopped = entity.regulated_target_temp

        # The plugin restarts: the first setpoint sent is the one calculated while stopped
        manager.want_stop = False
        now = now + timedelta(minutes=1)
        entity._set_now(now)
        with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
            await entity.async_control_heating(force=True)
            assert entity.vtherm_hvac_mode == VThermHvacMode_HEAT
            assert entity.keeps_regulating_when_stopped is False
            sent = [c.args[2]["temperature"] for c in _set_temperature_calls(mock_service_call)]
        assert sent
        assert sent[0] == round_to_nearest(regulated_while_stopped + 6, 0.5)  # device offset 20 - 14

        entity.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_restart_sends_at_once_without_a_forced_cycle(hass: HomeAssistant, skip_send_event):
    """A restart through a non-forced cycle, within the regulation period of the last calculation,
    sends the target calculated while stopped at once and doesn't defer it"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory(keep_regulating=True))

    try:
        now: datetime = datetime.now(tz=get_tz(hass))
        entity, manager, fake_underlying_climate = await _start_heating(hass, now)
        await _stop(entity, manager, fake_underlying_climate)

        now = now + timedelta(minutes=10)
        entity._set_now(now)
        await send_temperature_change_event(entity, 14, now)
        await entity.async_control_heating(force=True)
        regulated_while_stopped = entity.regulated_target_temp

        # 1 minute later (the regulation period is 2 minutes) the plugin restarts out of cycle
        now = now + timedelta(minutes=1)
        entity._set_now(now)
        manager.want_stop = False
        await manager.refresh_state()
        entity.requested_state.force_changed()
        with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
            await entity.update_states(force=False)
            assert entity.vtherm_hvac_mode == VThermHvacMode_HEAT
            sent = [c.args[2]["temperature"] for c in _set_temperature_calls(mock_service_call)]
        assert sent == [round_to_nearest(regulated_while_stopped + 6, 0.5)]  # device offset 20 - 14

        entity.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_first_send_after_regulating_stopped_is_forced(hass: HomeAssistant, skip_send_event):
    """Even when the restart doesn't force it (a device which reports no mode change), the first send
    after regulating stopped is not deferred by the regulation period"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory(keep_regulating=True))

    try:
        now: datetime = datetime.now(tz=get_tz(hass))
        entity, manager, fake_underlying_climate = await _start_heating(hass, now)
        await _stop(entity, manager, fake_underlying_climate)

        now = now + timedelta(minutes=10)
        entity._set_now(now)
        await send_temperature_change_event(entity, 14, now)
        await entity.async_control_heating(force=True)
        regulated_while_stopped = entity.regulated_target_temp

        now = now + timedelta(minutes=1)
        entity._set_now(now)
        # A first call outside heat/cool sends the raw target and doesn't use up the forced send
        with patch.object(ThermostatOverClimate, "vtherm_hvac_mode", VThermHvacMode_FAN_ONLY), patch.object(ThermostatOverClimate, "hvac_off_reason", None), patch(
            "homeassistant.core.ServiceRegistry.async_call"
        ):
            await entity._send_regulated_temperature(force=False)
        assert entity._regulated_while_stopped is True

        with patch.object(ThermostatOverClimate, "vtherm_hvac_mode", VThermHvacMode_HEAT), patch.object(ThermostatOverClimate, "hvac_off_reason", None), patch(
            "homeassistant.core.ServiceRegistry.async_call"
        ) as mock_service_call:
            await entity._send_regulated_temperature(force=False)
            sent = [c.args[2]["temperature"] for c in _set_temperature_calls(mock_service_call)]
        assert sent == [round_to_nearest(regulated_while_stopped + 6, 0.5)]
        assert entity._regulated_while_stopped is False

        entity.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_setpoint_modifiers_not_called_while_stopped(hass: HomeAssistant, skip_send_event):
    """Setpoint modifiers only see values which are sent: no call while regulating stopped"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory(keep_regulating=True))

    try:
        now: datetime = datetime.now(tz=get_tz(hass))
        entity, manager, fake_underlying_climate = await _start_heating(hass, now)
        await _stop(entity, manager, fake_underlying_climate)

        now = now + timedelta(minutes=10)
        entity._set_now(now)
        with patch.object(ThermostatOverClimate, "_setpoint_modifiers", [MagicMock()]), patch.object(ThermostatOverClimate, "_adjust_regulated_temperature") as mock_adjust:
            await send_temperature_change_event(entity, 14, now)
            await entity.async_control_heating(force=True)
            mock_adjust.assert_not_called()

        entity.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_regulation_frozen_when_stopped_without_the_flag(hass: HomeAssistant, skip_send_event):
    """Without keep_regulating_when_stopped, a stopped VTherm keeps today's behaviour: no regulation"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory(keep_regulating=False))

    try:
        now: datetime = datetime.now(tz=get_tz(hass))
        entity, manager, fake_underlying_climate = await _start_heating(hass, now)

        await _stop(entity, manager, fake_underlying_climate)
        assert entity.keeps_regulating_when_stopped is False
        frozen_regulated = entity.regulated_target_temp
        frozen_error = entity._regulation_algo.accumulated_error

        now = now + timedelta(minutes=10)
        entity._set_now(now)
        await send_temperature_change_event(entity, 14, now)
        await entity.async_control_heating(force=True)

        assert entity.regulated_target_temp == frozen_regulated
        assert entity._regulation_algo.accumulated_error == frozen_error

        entity.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


@pytest.mark.parametrize(
    "hvac_off_reason, keep_regulating, expected",
    [
        (HVAC_OFF_REASON_AUTO_START_STOP, True, True),
        (HVAC_OFF_REASON_MANUAL, True, False),
        (HVAC_OFF_REASON_WINDOW_DETECTION, True, False),
        (HVAC_OFF_REASON_AUTO_START_STOP, False, False),
    ],
)
async def test_keeps_regulating_only_for_an_auto_start_stop_off(hass: HomeAssistant, skip_send_event, hvac_off_reason, keep_regulating, expected):
    """Another off reason (manual, window) never keeps the regulation, whatever the slot owner asks"""

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory(keep_regulating=keep_regulating))

    try:
        now: datetime = datetime.now(tz=get_tz(hass))
        entity, _manager, _climate = await _start_heating(hass, now)
        with patch.object(ThermostatOverClimate, "vtherm_hvac_mode", VThermHvacMode_OFF), patch.object(ThermostatOverClimate, "hvac_off_reason", hvac_off_reason):
            assert entity.keeps_regulating_when_stopped is expected

        entity.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_without_external_manager_never_keeps_regulating(hass: HomeAssistant, skip_send_event):
    """Without an external auto-start/stop plugin, keeps_regulating_when_stopped is False"""
    now: datetime = datetime.now(tz=get_tz(hass))
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_CONFIG_USE_DEVICE_TEMP,
    )
    await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {})
    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    entity._set_now(now)
    assert entity.auto_start_stop_manager is None
    with patch.object(ThermostatOverClimate, "vtherm_hvac_mode", VThermHvacMode_OFF), patch.object(ThermostatOverClimate, "hvac_off_reason", HVAC_OFF_REASON_AUTO_START_STOP):
        assert entity.keeps_regulating_when_stopped is False
    entity.remove_thermostat()
