# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

"""Core state-arbitration regression tests for the external auto_start_stop plugin slot."""

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN, SERVICE_SET_PRESET_MODE
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat.base_manager import BaseFeatureManager
from custom_components.versatile_thermostat.thermostat_climate import ThermostatOverClimate
from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

TEMPS = {
    "frost": 7.0,
    "eco": 17.0,
    "comfort": 19.0,
    "boost": 21.0,
    "eco_ac": 27.0,
    "comfort_ac": 25.0,
    "boost_ac": 23.0,
    "frost_away": 7.1,
    "eco_away": 17.1,
    "comfort_away": 19.1,
    "boost_away": 21.1,
    "eco_ac_away": 27.1,
    "comfort_ac_away": 25.1,
    "boost_ac_away": 23.1,
}


class FakeAutoStartStopManager(BaseFeatureManager):
    """Minimal external feature manager owning the auto_start_stop plugin slot."""

    def __init__(self, thermostat) -> None:
        super().__init__(thermostat, thermostat.hass, "fake_auto_start_stop")
        self.want_stop = False
        self._stopped = False
        self._stop_mode: VThermHvacMode = VThermHvacMode_OFF
        self.reset_switch_delay_calls = 0

    def post_init(self, entry_infos) -> None:
        """Nothing to initialize."""

    async def start_listening(self, force: bool = False) -> None:
        """Nothing to listen."""

    async def refresh_state(self) -> bool:
        """Apply the test-controlled stop decision."""
        self._stopped = self.want_stop
        return self._stopped

    async def refresh_and_update_if_changed(self) -> bool:
        """Mirror the plugin's temperature-event hook."""
        old = self._stopped
        new = await self.refresh_state()
        if old != new:
            await self._vtherm.async_request_state_refresh()
            return True
        return False

    def reset_switch_delay(self) -> None:
        """Record delay resets triggered on preset or target temperature changes."""
        self.reset_switch_delay_calls += 1

    async def set_stop_mode(self, stop_mode: VThermHvacMode) -> None:
        """Update the stop mode and refresh the thermostat when currently stopped."""
        self._stop_mode = stop_mode
        if self._stopped:
            await self._vtherm.async_request_state_refresh()

    @property
    def is_auto_stop_detected(self) -> bool:
        return self._stopped

    @property
    def stop_mode(self) -> VThermHvacMode:
        return self._stop_mode

    @property
    def is_configured(self) -> bool:
        return True

    @property
    def is_detected(self) -> bool:
        return self._stopped

    def add_custom_attributes(self, extra_state_attributes: dict) -> None:
        extra_state_attributes["is_auto_start_stop_configured"] = True
        extra_state_attributes["auto_start_stop_manager"] = {
            "is_auto_stop_detected": self._stopped,
            "auto_start_stop_stop_mode": str(self._stop_mode),
        }


class FakeAutoStartStopFactory:
    """Factory registering FakeAutoStartStopManager under the stable slot name."""

    name = CONF_AUTO_START_STOP_STABLE_NAME

    def supports(self, thermostat) -> bool:
        return getattr(thermostat, "is_over_climate", False)

    def create(self, thermostat) -> FakeAutoStartStopManager:
        return FakeAutoStartStopManager(thermostat)


def _build_over_climate_entry(
    *,
    use_window: bool = False,
    use_motion: bool = False,
    use_presence: bool = True,
) -> MockConfigEntry:
    """Build an over_climate entry for auto_start_stop slot arbitration tests."""
    data = {
        CONF_NAME: "overClimate",
        CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
        CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
        CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
        CONF_CYCLE_MIN: 5,
        CONF_TEMP_MIN: 15,
        CONF_TEMP_MAX: 30,
        CONF_USE_WINDOW_FEATURE: use_window,
        CONF_USE_MOTION_FEATURE: use_motion,
        CONF_USE_POWER_FEATURE: False,
        CONF_USE_PRESENCE_FEATURE: use_presence,
        CONF_UNDERLYING_LIST: ["climate.mock_climate"],
        CONF_MINIMAL_ACTIVATION_DELAY: 30,
        CONF_MINIMAL_DEACTIVATION_DELAY: 0,
        CONF_SAFETY_DELAY_MIN: 5,
        CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        CONF_AC_MODE: True,
    }
    if use_presence:
        data[CONF_PRESENCE_SENSOR] = "binary_sensor.presence_sensor"
    if use_window:
        data[CONF_WINDOW_SENSOR] = "binary_sensor.window_sensor"
        data[CONF_WINDOW_DELAY] = 10
    if use_motion:
        data[CONF_MOTION_SENSOR] = "binary_sensor.mock_motion_sensor"
        data[CONF_MOTION_DELAY] = 10
        data[CONF_MOTION_OFF_DELAY] = 30
        data[CONF_MOTION_PRESET] = "comfort"
        data[CONF_NO_MOTION_PRESET] = "eco"

    return MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="overClimateUniqueId",
        data=data,
    )


@pytest.mark.parametrize("inhibited", [False, True], ids=["auto-stop", "inhibited-auto-stop"])
async def test_auto_start_stop_off_preset_change_updates_climate_state(
    hass: HomeAssistant, skip_hass_states_is_state, inhibited: bool
):
    """A preset change is visible while auto-start/stop keeps the VTherm off, also when inhibited."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory())
    try:
        config_entry = _build_over_climate_entry(use_window=False, use_presence=True)
        await create_and_register_mock_climate(
            hass,
            "mock_climate",
            "mock_climate",
            {},
            hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT],
        )
        vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")
        await set_all_climate_preset_temp(hass, vtherm, TEMPS, "overclimate")
        manager: FakeAutoStartStopManager = vtherm.auto_start_stop_manager
        assert isinstance(manager, FakeAutoStartStopManager)

        now = datetime.now(tz=get_tz(hass))
        await send_presence_change_event(vtherm, True, False, now)
        await send_temperature_change_event(vtherm, 16, now, True)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await vtherm.async_set_preset_mode(VThermPreset.ECO)
        await hass.async_block_till_done()

        now += timedelta(minutes=5)
        vtherm._set_now(now)
        manager.want_stop = True
        await send_temperature_change_event(vtherm, 19, now, False)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_OFF, timeout=3.0, hass=hass)
        await hass.async_block_till_done()

        assert vtherm.hvac_mode == VThermHvacMode_OFF
        assert vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP
        assert manager.is_auto_stop_detected is True

        expected_off_reason = HVAC_OFF_REASON_AUTO_START_STOP
        expected_published_inhibition = None
        if inhibited:
            await vtherm.async_set_inhibition(True)
            await hass.async_block_till_done()
            expected_off_reason = HVAC_OFF_REASON_INHIBITION
            expected_published_inhibition = True
            assert vtherm.is_inhibited is True
            assert vtherm.hvac_off_reason == expected_off_reason
            assert manager.is_auto_stop_detected is True

        climate_state = hass.states.get(vtherm.entity_id)
        assert climate_state is not None
        assert (
            vtherm.requested_state.hvac_mode,
            vtherm.requested_state.preset,
            vtherm.current_state.hvac_mode,
            vtherm.current_state.preset,
            vtherm.current_state.target_temperature,
            climate_state.state,
            climate_state.attributes.get("preset_mode"),
            climate_state.attributes.get("temperature"),
            climate_state.attributes["specific_states"]["hvac_off_reason"],
            climate_state.attributes["auto_start_stop_manager"]["is_auto_stop_detected"],
            vtherm.is_inhibited,
            climate_state.attributes["specific_states"].get("inhibition", {}).get("inhibited"),
        ) == (
            VThermHvacMode_HEAT,
            VThermPreset.ECO,
            VThermHvacMode_OFF,
            VThermPreset.ECO,
            17.0,
            VThermHvacMode_OFF,
            VThermPreset.ECO,
            17.0,
            expected_off_reason,
            True,
            inhibited,
            expected_published_inhibition,
        )

        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_PRESET_MODE,
            {
                "entity_id": vtherm.entity_id,
                "preset_mode": VThermPreset.FROST,
            },
            blocking=True,
        )
        await hass.async_block_till_done()

        climate_state = hass.states.get(vtherm.entity_id)
        assert climate_state is not None
        assert (
            vtherm.requested_state.hvac_mode,
            vtherm.requested_state.preset,
            vtherm.current_state.hvac_mode,
            vtherm.current_state.preset,
            vtherm.current_state.target_temperature,
            vtherm.hvac_mode,
            vtherm.hvac_off_reason,
            climate_state.state,
            climate_state.attributes.get("preset_mode"),
            climate_state.attributes.get("temperature"),
            climate_state.attributes["specific_states"]["hvac_off_reason"],
            climate_state.attributes["auto_start_stop_manager"]["is_auto_stop_detected"],
            vtherm.is_inhibited,
            climate_state.attributes["specific_states"].get("inhibition", {}).get("inhibited"),
        ) == (
            VThermHvacMode_HEAT,
            VThermPreset.FROST,
            VThermHvacMode_OFF,
            VThermPreset.FROST,
            7.0,
            VThermHvacMode_OFF,
            expected_off_reason,
            VThermHvacMode_OFF,
            VThermPreset.FROST,
            7.0,
            expected_off_reason,
            True,
            inhibited,
            expected_published_inhibition,
        )

        vtherm.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_timed_preset_stays_effective_while_auto_stop_is_active(
    hass: HomeAssistant, skip_hass_states_is_state
):
    """A timed preset keeps its target through auto-stop and when heating resumes."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory())
    try:
        config_entry = _build_over_climate_entry(use_window=False, use_presence=True)
        await create_and_register_mock_climate(
            hass,
            "mock_climate",
            "mock_climate",
            {},
            hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT],
        )
        vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")
        await set_all_climate_preset_temp(hass, vtherm, TEMPS, "overclimate")
        manager: FakeAutoStartStopManager = vtherm.auto_start_stop_manager
        assert isinstance(manager, FakeAutoStartStopManager)

        now = datetime.now(tz=get_tz(hass))
        await send_presence_change_event(vtherm, True, False, now)
        await send_temperature_change_event(vtherm, 16, now, True)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await vtherm.async_set_preset_mode(VThermPreset.ECO)

        now += timedelta(minutes=5)
        vtherm._set_now(now)
        manager.want_stop = True
        await send_temperature_change_event(vtherm, 19, now, False)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_OFF, timeout=3.0, hass=hass)
        assert vtherm.current_state.preset == VThermPreset.ECO

        await vtherm.service_set_timed_preset("comfort", 30)
        assert vtherm.requested_state.preset == VThermPreset.ECO
        assert vtherm.current_state.hvac_mode == VThermHvacMode_OFF
        assert vtherm.current_state.preset == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19.0

        now += timedelta(minutes=5)
        vtherm._set_now(now)
        manager.want_stop = False
        await send_temperature_change_event(vtherm, 16, now, False)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_HEAT, timeout=3.0, hass=hass)
        await hass.async_block_till_done()

        assert vtherm.requested_state.preset == VThermPreset.ECO
        assert vtherm.current_state.preset == VThermPreset.COMFORT
        assert vtherm.target_temperature == 19.0
        vtherm.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_auto_start_stop_fast_heat_window(
    hass: HomeAssistant, skip_hass_states_is_state
):
    """Window detection takes precedence over auto-stop and closing the window restores auto-stop."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory())
    try:
        config_entry = _build_over_climate_entry(use_window=True, use_presence=True)
        await create_and_register_mock_climate(
            hass,
            "mock_climate",
            "mock_climate",
            {},
            hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT],
        )

        vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")
        assert vtherm is not None
        await set_all_climate_preset_temp(hass, vtherm, TEMPS, "overclimate")
        manager: FakeAutoStartStopManager = vtherm.auto_start_stop_manager
        assert isinstance(manager, FakeAutoStartStopManager)

        now = datetime.now(tz=get_tz(hass))

        # 1. Start in Heat + Comfort with window closed
        await send_window_change_event(vtherm, False, False, now, False)
        await send_presence_change_event(vtherm, True, False, now)
        await send_temperature_change_event(vtherm, 18, now, True)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()

        assert vtherm.target_temperature == 19.0
        assert vtherm.hvac_mode == VThermHvacMode_HEAT

        # 2. Plugin triggers auto-stop
        now += timedelta(minutes=5)
        vtherm._set_now(now)
        manager.want_stop = True
        await send_temperature_change_event(vtherm, 21, now, False)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_OFF, timeout=3.0, hass=hass)

        assert vtherm.hvac_mode == VThermHvacMode_OFF
        assert vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP

        # 3. Open window -> window takes precedence in hvac_off_reason
        now += timedelta(minutes=2)
        with patch("homeassistant.helpers.condition.state", return_value=True):
            vtherm._set_now(now)
            try_function = await send_window_change_event(vtherm, True, False, now, sleep=False)
            await try_function(None)
            await wait_for_local_condition(lambda: vtherm.hvac_off_reason == HVAC_OFF_REASON_WINDOW_DETECTION, timeout=3.0, hass=hass)

            assert vtherm.hvac_mode == VThermHvacMode_OFF
            assert vtherm.hvac_off_reason == HVAC_OFF_REASON_WINDOW_DETECTION
            assert vtherm.window_state == STATE_ON

        # 4. Close window -> VTherm stays off under auto-start/stop reason
        now += timedelta(minutes=2)
        with patch("homeassistant.helpers.condition.state", return_value=True):
            vtherm._set_now(now)
            try_function = await send_window_change_event(vtherm, False, True, now, sleep=False)
            await try_function(None)
            await wait_for_local_condition(lambda: vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP, timeout=3.0, hass=hass)

            assert vtherm.hvac_mode == VThermHvacMode_OFF
            assert vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP
            assert vtherm.window_state == STATE_OFF

        vtherm.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_auto_start_stop_fast_heat_window_mixed(
    hass: HomeAssistant, skip_hass_states_is_state
):
    """When window opens first, then auto-stop triggers, closing the window leaves auto-stop active."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory())
    try:
        config_entry = _build_over_climate_entry(use_window=True, use_presence=True)
        await create_and_register_mock_climate(
            hass,
            "mock_climate",
            "mock_climate",
            {},
            hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT],
        )

        vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")
        assert vtherm is not None
        await set_all_climate_preset_temp(hass, vtherm, TEMPS, "overclimate")
        manager: FakeAutoStartStopManager = vtherm.auto_start_stop_manager
        assert isinstance(manager, FakeAutoStartStopManager)

        now = datetime.now(tz=get_tz(hass))

        # 1. Start in Heat + Comfort
        await send_window_change_event(vtherm, False, False, now, False)
        await send_presence_change_event(vtherm, True, False, now)
        await send_temperature_change_event(vtherm, 18, now, True)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()
        assert vtherm.hvac_mode == VThermHvacMode_HEAT

        # 2. Open window first
        now += timedelta(minutes=2)
        with patch("homeassistant.helpers.condition.state", return_value=True):
            vtherm._set_now(now)
            try_function = await send_window_change_event(vtherm, True, False, now, sleep=False)
            await try_function(None)
            await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_OFF, timeout=3.0, hass=hass)

            assert vtherm.hvac_off_reason == HVAC_OFF_REASON_WINDOW_DETECTION
            assert vtherm.window_state == STATE_ON

        # 3. Auto-stop detected while window is still open -> window reason keeps priority
        now += timedelta(minutes=7)
        vtherm._set_now(now)
        manager.want_stop = True
        await send_temperature_change_event(vtherm, 21, now, True)
        await hass.async_block_till_done()

        assert vtherm.hvac_mode == VThermHvacMode_OFF
        assert vtherm.hvac_off_reason == HVAC_OFF_REASON_WINDOW_DETECTION
        assert manager.is_auto_stop_detected is True

        # 4. Close window -> VTherm remains OFF with auto-start/stop reason
        now += timedelta(minutes=2)
        with patch("homeassistant.helpers.condition.state", return_value=True):
            vtherm._set_now(now)
            try_function = await send_window_change_event(vtherm, False, True, now, sleep=False)
            await try_function(None)
            await wait_for_local_condition(lambda: vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP, timeout=3.0, hass=hass)

            assert vtherm.hvac_mode == VThermHvacMode_OFF
            assert vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP
            assert vtherm.window_state == STATE_OFF

        vtherm.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_auto_start_stop_dry_stop_mode_uses_ac_preset_temp(
    hass: HomeAssistant, skip_hass_states_is_state
):
    """Regression test: COOL mode stopped in DRY keeps the AC preset temperature (comfort_ac)."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory())
    try:
        config_entry = _build_over_climate_entry(use_window=False, use_presence=True)
        await create_and_register_mock_climate(
            hass,
            "mock_climate",
            "mock_climate",
            {},
            hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT, VThermHvacMode_DRY],
        )

        vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")
        assert vtherm is not None
        await set_all_climate_preset_temp(hass, vtherm, TEMPS, "overclimate")
        manager: FakeAutoStartStopManager = vtherm.auto_start_stop_manager
        assert isinstance(manager, FakeAutoStartStopManager)
        await manager.set_stop_mode(VThermHvacMode_DRY)

        now = datetime.now(tz=get_tz(hass))
        await send_presence_change_event(vtherm, True, False, now)
        await send_temperature_change_event(vtherm, 27, now, True)
        await vtherm.async_set_hvac_mode(VThermHvacMode_COOL)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()

        assert vtherm.target_temperature == 25.0
        assert vtherm.hvac_mode == VThermHvacMode_COOL

        now += timedelta(minutes=5)
        vtherm._set_now(now)
        manager.want_stop = True
        await send_temperature_change_event(vtherm, 23, now, True)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_DRY, timeout=3.0, hass=hass)

        assert vtherm.hvac_mode == VThermHvacMode_DRY
        assert manager.is_auto_stop_detected is True
        assert vtherm.target_temperature == 25.0

        await hass.async_block_till_done()
        assert vtherm.hvac_mode == VThermHvacMode_DRY
        assert vtherm.target_temperature == 25.0

        vtherm.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_auto_start_stop_cool_activity_window_keeps_auto_stop(
    hass: HomeAssistant, skip_hass_states_is_state
):
    """COOL + ACTIVITY preset keeps auto-stop and AC target across window open/close."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory())
    try:
        config_entry = _build_over_climate_entry(use_window=True, use_motion=True, use_presence=True)
        await create_and_register_mock_climate(
            hass,
            "mock_climate",
            "mock_climate",
            {},
            hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT],
        )

        vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")
        assert vtherm is not None
        await set_all_climate_preset_temp(hass, vtherm, TEMPS, "overclimate")
        manager: FakeAutoStartStopManager = vtherm.auto_start_stop_manager
        assert isinstance(manager, FakeAutoStartStopManager)

        now = datetime.now(tz=get_tz(hass))
        await send_window_change_event(vtherm, False, False, now, False)
        await send_presence_change_event(vtherm, True, False, now)
        await send_temperature_change_event(vtherm, 29, now, True)
        await vtherm.async_set_hvac_mode(VThermHvacMode_COOL)
        await vtherm.async_set_preset_mode(VThermPreset.ACTIVITY)
        await hass.async_block_till_done()

        assert vtherm.hvac_mode == VThermHvacMode_COOL
        assert vtherm.target_temperature == 27.0

        now += timedelta(minutes=5)
        vtherm._set_now(now)
        manager.want_stop = True
        await send_temperature_change_event(vtherm, 25, now, True)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_OFF, timeout=3.0, hass=hass)

        assert vtherm.hvac_mode == VThermHvacMode_OFF
        assert vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP
        assert manager.is_auto_stop_detected is True
        assert vtherm.target_temperature == 27.0

        now += timedelta(minutes=2)
        with patch("homeassistant.helpers.condition.state", return_value=True):
            vtherm._set_now(now)
            try_function = await send_window_change_event(vtherm, True, False, now, sleep=False)
            await try_function(None)
            await hass.async_block_till_done()

            assert vtherm.window_state == STATE_ON
            assert vtherm.hvac_mode == VThermHvacMode_OFF
            assert vtherm.hvac_off_reason == HVAC_OFF_REASON_WINDOW_DETECTION

        now += timedelta(minutes=1)
        with patch("homeassistant.helpers.condition.state", return_value=True):
            vtherm._set_now(now)
            try_function = await send_window_change_event(vtherm, False, True, now, sleep=False)
            await try_function(None)
            await hass.async_block_till_done()

            assert vtherm.window_state == STATE_OFF
            assert vtherm.hvac_mode == VThermHvacMode_OFF
            assert vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP
            assert manager.is_auto_stop_detected is True
            assert vtherm.target_temperature == 27.0

        vtherm.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)


async def test_auto_start_stop_stop_mode_transitions(
    hass: HomeAssistant, skip_hass_states_is_state
):
    """Switching stop_mode (fan_only -> off -> dry) and releasing auto-stop updates hvac_mode and reasons."""
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    api.register_feature_manager(FakeAutoStartStopFactory())
    try:
        config_entry = _build_over_climate_entry(use_window=False, use_presence=False)
        await create_and_register_mock_climate(
            hass,
            "mock_climate",
            "mock_climate",
            {},
            hvac_modes=[
                VThermHvacMode_OFF,
                VThermHvacMode_COOL,
                VThermHvacMode_HEAT,
                VThermHvacMode_FAN_ONLY,
                VThermHvacMode_DRY,
            ],
        )

        vtherm: ThermostatOverClimate = await create_thermostat(hass, config_entry, "climate.overclimate")
        assert vtherm is not None
        base_temps = {k: v for k, v in TEMPS.items() if not k.endswith("_away")}
        await set_all_climate_preset_temp(hass, vtherm, base_temps, "overclimate")
        manager: FakeAutoStartStopManager = vtherm.auto_start_stop_manager
        assert isinstance(manager, FakeAutoStartStopManager)

        now = datetime.now(tz=get_tz(hass))
        await send_temperature_change_event(vtherm, 18, now, True)
        await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
        await vtherm.async_set_preset_mode(VThermPreset.COMFORT)
        await hass.async_block_till_done()
        assert vtherm.hvac_mode == VThermHvacMode_HEAT

        # 1. Stop with fan_only
        await manager.set_stop_mode(VThermHvacMode_FAN_ONLY)
        now += timedelta(minutes=5)
        vtherm._set_now(now)
        manager.want_stop = True
        await send_temperature_change_event(vtherm, 21, now, False)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_FAN_ONLY, timeout=3.0, hass=hass)

        assert manager.is_auto_stop_detected is True
        assert vtherm.hvac_mode == VThermHvacMode_FAN_ONLY
        assert vtherm.hvac_off_reason is None
        assert vtherm.hvac_mode_reason == HVAC_MODE_REASON_AUTO_START_STOP_FAN_ONLY

        # 2. Switch stop mode to off while stopped
        await manager.set_stop_mode(VThermHvacMode_OFF)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_OFF, timeout=3.0, hass=hass)
        assert vtherm.hvac_off_reason == HVAC_OFF_REASON_AUTO_START_STOP
        assert vtherm.hvac_mode_reason == HVAC_OFF_REASON_AUTO_START_STOP

        # 3. Switch stop mode to dry while stopped
        await manager.set_stop_mode(VThermHvacMode_DRY)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_DRY, timeout=3.0, hass=hass)
        assert vtherm.hvac_off_reason is None
        assert vtherm.hvac_mode_reason == HVAC_MODE_REASON_AUTO_START_STOP_DRY

        # 4. Release auto-stop -> resume HEAT
        now += timedelta(minutes=20)
        vtherm._set_now(now)
        manager.want_stop = False
        await send_temperature_change_event(vtherm, 18, now, True)
        await wait_for_local_condition(lambda: vtherm.hvac_mode == VThermHvacMode_HEAT, timeout=3.0, hass=hass)

        assert manager.is_auto_stop_detected is False
        assert vtherm.hvac_mode == VThermHvacMode_HEAT
        assert vtherm.hvac_off_reason is None
        assert vtherm.hvac_mode_reason is None

        vtherm.remove_thermostat()
    finally:
        api.unregister_feature_manager(CONF_AUTO_START_STOP_STABLE_NAME)
