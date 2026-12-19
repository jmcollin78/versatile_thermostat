# pylint: disable=unused-argument, line-too-long, protected-access, too-many-lines
""" Test the Timed Preset feature manager and services """
import logging
import math
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock

import pytest

from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.feature_timed_preset_manager import FeatureTimedPresetManager, MAX_PRESET_EXPIRATION_HOLD_SEC
from custom_components.versatile_thermostat.vtherm_hvac_mode import VThermHvacMode_OFF, VThermHvacMode_HEAT
from custom_components.versatile_thermostat.vtherm_preset import VThermPreset

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

logging.getLogger().setLevel(logging.DEBUG)


async def test_timed_preset_manager_init(hass: HomeAssistant):
    """Test the FeatureTimedPresetManager initialization"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"

    manager = FeatureTimedPresetManager(vtherm, hass)

    assert manager is not None
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None
    assert manager.is_configured is True


async def test_timed_preset_manager_set_timed_preset(hass: HomeAssistant):
    """Test setting a timed preset"""
    # Create a mock VTherm
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm.requested_state = MagicMock()
    vtherm.requested_state.preset = VThermPreset.ECO
    vtherm.requested_state.force_changed = MagicMock()
    vtherm.update_states = AsyncMock()
    vtherm.update_custom_attributes = MagicMock()
    vtherm.send_event = MagicMock()

    now = datetime(2026, 1, 2, 10, 0, 0)
    vtherm.now = now

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Set a timed preset for 30 minutes
    result = await manager.set_timed_preset(VThermPreset.BOOST, 30)

    assert result is True
    assert manager.is_timed_preset_active is True
    assert manager.timed_preset == VThermPreset.BOOST
    assert manager.timed_preset_end_time == now + timedelta(minutes=30)
    # The timed preset is effective only: the desired preset stays untouched
    vtherm.requested_state.set_preset.assert_not_called()

    # Check that events were sent
    vtherm.send_event.assert_called_once()
    call_args = vtherm.send_event.call_args
    assert call_args[1]["data"]["type"] == "start"
    assert call_args[1]["data"]["preset"] == str(VThermPreset.BOOST)
    assert call_args[1]["data"]["duration_minutes"] == 30
    assert call_args[1]["data"]["original_preset"] == str(VThermPreset.ECO)

    # Check that vtherm was updated
    vtherm.requested_state.force_changed.assert_called_once()
    vtherm.update_states.assert_called_once_with(force=True, _command_cause=None)
    vtherm.update_custom_attributes.assert_called_once()


async def test_timed_preset_manager_invalid_preset(hass: HomeAssistant):
    """Test setting an invalid preset"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT]  # BOOST not available
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Try to set an unavailable preset
    result = await manager.set_timed_preset(VThermPreset.BOOST, 30)

    assert result is False
    assert manager.is_timed_preset_active is False


async def test_timed_preset_manager_invalid_duration(hass: HomeAssistant):
    """Test setting a preset with invalid duration"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Try to set with zero duration
    result = await manager.set_timed_preset(VThermPreset.BOOST, 0)
    assert result is False

    # Try to set with negative duration
    result = await manager.set_timed_preset(VThermPreset.BOOST, -10)
    assert result is False


async def test_timed_preset_manager_cancel_timed_preset(hass: HomeAssistant):
    """Test cancelling a timed preset"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm.requested_state = MagicMock()
    vtherm.requested_state.preset = VThermPreset.ECO
    vtherm.requested_state.force_changed = MagicMock()
    vtherm.update_states = AsyncMock()
    vtherm.update_custom_attributes = MagicMock()
    vtherm.send_event = MagicMock()
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # First, set a timed preset
    await manager.set_timed_preset(VThermPreset.BOOST, 30)
    assert manager.is_timed_preset_active is True

    # Reset mocks
    vtherm.send_event.reset_mock()
    vtherm.requested_state.force_changed.reset_mock()
    vtherm.update_states.reset_mock()

    # Cancel the timed preset
    result = await manager.cancel_timed_preset()

    assert result is True
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None
    # The end applies the desired preset by not forcing one: nothing is written back
    vtherm.requested_state.set_preset.assert_not_called()

    # Check that events were sent
    vtherm.send_event.assert_called_once()
    call_args = vtherm.send_event.call_args
    assert call_args[1]["data"]["type"] == "end"
    assert call_args[1]["data"]["cause"] == "cancelled"


async def test_timed_preset_manager_cancel_when_not_active(hass: HomeAssistant):
    """Test cancelling when no timed preset is active"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Cancel when not active
    result = await manager.cancel_timed_preset()

    assert result is False


async def test_timed_preset_manager_refresh_state(hass: HomeAssistant):
    """Test refresh_state method"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm.requested_state = MagicMock()
    vtherm.requested_state.preset = VThermPreset.ECO
    vtherm.requested_state.force_changed = MagicMock()
    vtherm.update_states = AsyncMock()
    vtherm.update_custom_attributes = MagicMock()
    vtherm.send_event = MagicMock()
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # refresh_state when not active should return False
    result = await manager.refresh_state()
    assert result is False

    # Set a timed preset
    await manager.set_timed_preset(VThermPreset.BOOST, 30)

    # refresh_state when active should return True
    result = await manager.refresh_state()
    assert result is True


async def test_timed_preset_manager_remaining_time(hass: HomeAssistant):
    """Test remaining_time_min property"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm.requested_state = MagicMock()
    vtherm.requested_state.preset = VThermPreset.ECO
    vtherm.requested_state.force_changed = MagicMock()
    vtherm.update_states = AsyncMock()
    vtherm.update_custom_attributes = MagicMock()
    vtherm.send_event = MagicMock()

    start_time = datetime(2026, 1, 2, 10, 0, 0)
    vtherm.now = start_time

    manager = FeatureTimedPresetManager(vtherm, hass)

    # remaining_time_min when not active should be 0
    assert manager.remaining_time_min == 0

    # Set a timed preset for 30 minutes
    await manager.set_timed_preset(VThermPreset.BOOST, 30)

    # remaining_time_min should be 30
    assert manager.remaining_time_min == 30

    # Simulate time passing (10 minutes later)
    vtherm.now = start_time + timedelta(minutes=10)
    assert manager.remaining_time_min == 20

    # Simulate more time passing (25 minutes later from start)
    vtherm.now = start_time + timedelta(minutes=25)
    assert manager.remaining_time_min == 5

    # Simulate time after expiration (35 minutes later)
    vtherm.now = start_time + timedelta(minutes=35)
    assert manager.remaining_time_min == 0  # Should be 0, not negative


async def test_timed_preset_manager_custom_attributes(hass: HomeAssistant):
    """Test add_custom_attributes method"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm.requested_state = MagicMock()
    vtherm.requested_state.preset = VThermPreset.ECO
    vtherm.requested_state.force_changed = MagicMock()
    vtherm.update_states = AsyncMock()
    vtherm.update_custom_attributes = MagicMock()
    vtherm.send_event = MagicMock()
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Test when not active
    attrs = {}
    manager.add_custom_attributes(attrs)
    assert "timed_preset_manager" in attrs
    assert attrs["timed_preset_manager"]["is_active"] is False
    assert attrs["timed_preset_manager"]["remaining_time_min"] == 0
    assert attrs["timed_preset_manager"]["preset"] is None
    assert attrs["timed_preset_manager"]["end_time"] is None

    # Set a timed preset
    await manager.set_timed_preset(VThermPreset.BOOST, 30)

    # Test when active
    attrs = {}
    manager.add_custom_attributes(attrs)
    assert "timed_preset_manager" in attrs
    assert attrs["timed_preset_manager"]["is_active"] is True
    assert attrs["timed_preset_manager"]["preset"] == str(VThermPreset.BOOST)
    assert attrs["timed_preset_manager"]["remaining_time_min"] == 30
    assert attrs["timed_preset_manager"]["end_time"] is not None


async def test_service_set_timed_preset_success(hass: HomeAssistant):
    """Test the service_set_timed_preset method with valid preset"""
    # Create a BaseThermostat with mocked managers
    vtherm = BaseThermostat(hass, "unique_id", "test_vtherm", {})

    # Mock the necessary attributes
    vtherm._vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm._lock_manager = MagicMock()
    vtherm._lock_manager.check_is_locked = MagicMock(return_value=False)
    vtherm._timed_preset_manager = MagicMock()
    vtherm._timed_preset_manager.set_timed_preset = AsyncMock(return_value=True)

    # Call the service
    await vtherm.service_set_timed_preset("boost", 30)

    # Verify the timed_preset_manager was called correctly
    vtherm._timed_preset_manager.set_timed_preset.assert_called_once()
    call_args = vtherm._timed_preset_manager.set_timed_preset.call_args
    assert call_args[0][0] == VThermPreset.BOOST
    assert call_args[0][1] == 30


async def test_service_set_timed_preset_invalid_preset(hass: HomeAssistant):
    """Test the service_set_timed_preset method with invalid preset"""
    vtherm = BaseThermostat(hass, "unique_id", "test_vtherm", {})

    # Mock the necessary attributes - BOOST is not in the list
    vtherm._vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT]
    vtherm._lock_manager = MagicMock()
    vtherm._lock_manager.check_is_locked = MagicMock(return_value=False)

    # Call the service and expect an error
    with pytest.raises(ServiceValidationError) as exc_info:
        await vtherm.service_set_timed_preset("boost", 30)

    assert "boost" in str(exc_info.value)
    assert "not available" in str(exc_info.value)


async def test_service_set_timed_preset_invalid_duration(hass: HomeAssistant):
    """Test the service_set_timed_preset method with invalid duration"""
    vtherm = BaseThermostat(hass, "unique_id", "test_vtherm", {})

    vtherm._vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm._lock_manager = MagicMock()
    vtherm._lock_manager.check_is_locked = MagicMock(return_value=False)

    # Call the service with negative duration
    with pytest.raises(ServiceValidationError) as exc_info:
        await vtherm.service_set_timed_preset("boost", -10)

    assert "positive" in str(exc_info.value)


async def test_service_set_timed_preset_locked(hass: HomeAssistant):
    """Test the service_set_timed_preset method when thermostat is locked"""
    vtherm = BaseThermostat(hass, "unique_id", "test_vtherm", {})

    vtherm._vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm._lock_manager = MagicMock()
    vtherm._lock_manager.check_is_locked = MagicMock(return_value=True)
    vtherm._timed_preset_manager = MagicMock()
    vtherm._timed_preset_manager.set_timed_preset = AsyncMock(return_value=True)

    # Call the service (should return without doing anything)
    await vtherm.service_set_timed_preset("boost", 30)

    # Verify the timed_preset_manager was NOT called
    vtherm._timed_preset_manager.set_timed_preset.assert_not_called()


async def test_service_cancel_timed_preset_success(hass: HomeAssistant):
    """Test the service_cancel_timed_preset method"""
    vtherm = BaseThermostat(hass, "unique_id", "test_vtherm", {})

    vtherm._lock_manager = MagicMock()
    vtherm._lock_manager.check_is_locked = MagicMock(return_value=False)
    vtherm._timed_preset_manager = MagicMock()
    vtherm._timed_preset_manager.cancel_timed_preset = AsyncMock(return_value=True)

    # Call the service
    await vtherm.service_cancel_timed_preset()

    # Verify the timed_preset_manager was called
    vtherm._timed_preset_manager.cancel_timed_preset.assert_called_once()


async def test_service_cancel_timed_preset_locked(hass: HomeAssistant):
    """Test the service_cancel_timed_preset method when thermostat is locked"""
    vtherm = BaseThermostat(hass, "unique_id", "test_vtherm", {})

    vtherm._lock_manager = MagicMock()
    vtherm._lock_manager.check_is_locked = MagicMock(return_value=True)
    vtherm._timed_preset_manager = MagicMock()
    vtherm._timed_preset_manager.cancel_timed_preset = AsyncMock(return_value=True)

    # Call the service (should return without doing anything)
    await vtherm.service_cancel_timed_preset()

    # Verify the timed_preset_manager was NOT called
    vtherm._timed_preset_manager.cancel_timed_preset.assert_not_called()


async def test_restore_state_with_active_timed_preset(hass: HomeAssistant):
    """Test restore_state with an active timed preset that hasn't expired"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state with attributes
    old_state = MagicMock()
    now = vtherm.now
    end_time = now + timedelta(minutes=30)

    old_state.attributes = {
        "timed_preset_manager": {
            "is_active": True,
            "preset": str(VThermPreset.BOOST),
            "original_preset": str(VThermPreset.COMFORT),
            "end_time": end_time.isoformat(),
            "remaining_time_min": 30,
        }
    }

    # Mock requested_state so we can verify set_preset is called
    mock_requested_state = MagicMock()
    vtherm.requested_state = mock_requested_state

    # Mock async_track_point_in_time
    with patch(
        "custom_components.versatile_thermostat.feature_timed_preset_manager.async_track_point_in_time"
    ) as mock_track:
        mock_cancel = MagicMock()
        mock_track.return_value = mock_cancel

        # Call restore_state
        manager.restore_state(old_state)

        # Verify the manager state was restored
        assert manager.is_timed_preset_active is True
        assert manager.timed_preset == VThermPreset.BOOST
        assert manager.timed_preset_end_time == end_time

        # The desired preset is not overwritten while the timed preset is active
        mock_requested_state.set_preset.assert_not_called()

        # Verify the timer was scheduled
        mock_track.assert_called_once()
        call_args = mock_track.call_args
        assert call_args[0][0] == hass
        assert call_args[0][2] == end_time


async def test_restore_state_with_expired_timed_preset(hass: HomeAssistant):
    """Test restore_state with a timed preset that has expired during downtime"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    now = datetime(2026, 1, 2, 10, 0, 0)
    vtherm.now = now

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state with an expired timed preset
    old_state = MagicMock()
    end_time = now - timedelta(minutes=10)  # 10 minutes ago

    old_state.attributes = {
        "timed_preset_manager": {
            "is_active": True,
            "preset": str(VThermPreset.BOOST),
            "original_preset": str(VThermPreset.ECO),
            "end_time": end_time.isoformat(),
            "remaining_time_min": 0,
        }
    }

    # Mock requested_state so we can verify set_preset is called
    mock_requested_state = MagicMock()
    vtherm.requested_state = mock_requested_state

    with patch(
        "custom_components.versatile_thermostat.feature_timed_preset_manager.async_track_point_in_time"
    ) as mock_track:
        # Call restore_state
        manager.restore_state(old_state)

        # Verify the manager state was set but timer was NOT scheduled
        assert manager.is_timed_preset_active is True
        assert manager.timed_preset == VThermPreset.BOOST
        assert manager.timed_preset_end_time == end_time

        # Requested preset should not be overwritten when the timed preset already expired
        mock_requested_state.set_preset.assert_not_called()

        # Timer should not be scheduled for expired presets
        mock_track.assert_not_called()


async def test_restore_state_with_no_attributes(hass: HomeAssistant):
    """Test restore_state when old_state has no timed_preset_manager attributes"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state without timed_preset_manager attributes
    old_state = MagicMock()
    old_state.attributes = {}

    # Call restore_state
    manager.restore_state(old_state)

    # Verify the manager state was NOT changed
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None


async def test_restore_state_with_inactive_preset(hass: HomeAssistant):
    """Test restore_state when is_active is False"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state with is_active=False
    old_state = MagicMock()
    old_state.attributes = {
        "timed_preset_manager": {
            "is_active": False,
            "preset": str(VThermPreset.BOOST),
            "end_time": "2026-01-02T10:30:00",
            "remaining_time_min": 30,
        }
    }

    # Call restore_state
    manager.restore_state(old_state)

    # Verify the manager state was NOT changed
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None


async def test_restore_state_with_missing_end_time(hass: HomeAssistant):
    """Test restore_state when end_time is missing"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state without end_time
    old_state = MagicMock()
    old_state.attributes = {
        "timed_preset_manager": {
            "is_active": True,
            "preset": str(VThermPreset.BOOST),
            "end_time": None,
            "remaining_time_min": 30,
        }
    }

    # Call restore_state
    manager.restore_state(old_state)

    # Verify the manager state was NOT changed
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None


async def test_restore_state_with_missing_preset(hass: HomeAssistant):
    """Test restore_state when preset is missing"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state without preset
    old_state = MagicMock()
    now = vtherm.now
    end_time = now + timedelta(minutes=30)

    old_state.attributes = {
        "timed_preset_manager": {
            "is_active": True,
            "preset": None,
            "end_time": end_time.isoformat(),
            "remaining_time_min": 30,
        }
    }

    # Call restore_state
    manager.restore_state(old_state)

    # Verify the manager state was NOT changed
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None


async def test_restore_state_with_invalid_end_time(hass: HomeAssistant):
    """Test restore_state with invalid end_time format"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state with invalid end_time
    old_state = MagicMock()
    old_state.attributes = {
        "timed_preset_manager": {
            "is_active": True,
            "preset": str(VThermPreset.BOOST),
            "end_time": "invalid-datetime-format",
            "remaining_time_min": 30,
        }
    }

    # Call restore_state
    manager.restore_state(old_state)

    # Verify the manager state was NOT changed (error was caught)
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None


async def test_restore_state_with_none_attributes(hass: HomeAssistant):
    """Test restore_state when timed_preset_manager attribute is None"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.now = datetime(2026, 1, 2, 10, 0, 0)

    manager = FeatureTimedPresetManager(vtherm, hass)

    # Create a mock old_state with timed_preset_manager=None
    old_state = MagicMock()
    old_state.attributes = {
        "timed_preset_manager": None
    }

    # Call restore_state
    manager.restore_state(old_state)

    # Verify the manager state was NOT changed
    assert manager.is_timed_preset_active is False
    assert manager.timed_preset is None
    assert manager.timed_preset_end_time is None


def _hold_vtherm():
    """Return a mocked VTherm with an aware clock, as the runtime provides it"""
    vtherm = MagicMock()
    vtherm.name = "test_vtherm"
    vtherm.vtherm_preset_modes = [VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.BOOST]
    vtherm.requested_state = MagicMock()
    vtherm.requested_state.preset = VThermPreset.ECO
    vtherm.update_states = AsyncMock()
    vtherm.now = dt_util.now().replace(microsecond=0)
    return vtherm


@pytest.mark.parametrize(
    "origin, max_hold_sec",
    [("", 5), ("  ", 5), (None, 5), (3, 5), ("plugin", 0), ("plugin", -1), ("plugin", math.inf), ("plugin", math.nan), ("plugin", True), ("plugin", "5")],
)
async def test_hold_rejects_invalid_arguments(hass: HomeAssistant, origin, max_hold_sec):
    """An invalid hold request raises and leaves the manager unchanged"""
    vtherm = _hold_vtherm()
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 1)

    with pytest.raises(ValueError):
        await manager.async_hold_preset_expiration(origin, max_hold_sec)

    assert manager._expiration_holds == {}
    assert manager._is_expiration_held is False
    manager.stop_listening()


async def test_hold_blocks_expiration_until_last_release(hass: HomeAssistant):
    """Holds suspend the expiration without moving it; the last release applies an elapsed expiration"""
    vtherm = _hold_vtherm()
    start = vtherm.now
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 0.25)
    end_time = manager.timed_preset_end_time

    token1 = await manager.async_hold_preset_expiration("plugin", 20)
    token2 = await manager.async_hold_preset_expiration("plugin", 20)
    assert token1 != token2

    vtherm.now = start + timedelta(seconds=16)
    async_fire_time_changed(hass, vtherm.now)
    await hass.async_block_till_done()
    assert await manager.refresh_state() is True
    assert manager.is_timed_preset_active is True
    assert manager.timed_preset_end_time == end_time

    await manager.async_release_preset_expiration(token1)
    await manager.async_release_preset_expiration(token1)
    await manager.async_release_preset_expiration("unknown")
    assert manager.is_timed_preset_active is True

    await manager.async_release_preset_expiration(token2)
    assert manager.is_timed_preset_active is False
    # The overdue expiration applies the desired preset without writing it back
    vtherm.requested_state.set_preset.assert_not_called()


async def test_hold_release_reschedules_future_expiration(hass: HomeAssistant):
    """Releasing before the end time keeps the original expiry"""
    vtherm = _hold_vtherm()
    start = vtherm.now
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 1)

    token = await manager.async_hold_preset_expiration("plugin", 10)
    vtherm.now = start + timedelta(seconds=5)
    await manager.async_release_preset_expiration(token)
    assert manager.is_timed_preset_active is True

    vtherm.now = start + timedelta(seconds=61)
    async_fire_time_changed(hass, vtherm.now)
    await hass.async_block_till_done()
    assert manager.is_timed_preset_active is False


async def test_hold_is_bounded_by_core_limit(hass: HomeAssistant):
    """A hold longer than the core limit is released at the limit"""
    vtherm = _hold_vtherm()
    start = vtherm.now
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 0.25)

    await manager.async_hold_preset_expiration("plugin", 3600)

    vtherm.now = start + timedelta(seconds=MAX_PRESET_EXPIRATION_HOLD_SEC - 1)
    async_fire_time_changed(hass, vtherm.now)
    await hass.async_block_till_done()
    assert manager.is_timed_preset_active is True

    vtherm.now = start + timedelta(seconds=MAX_PRESET_EXPIRATION_HOLD_SEC + 1)
    async_fire_time_changed(hass, vtherm.now)
    await hass.async_block_till_done()
    assert manager._expiration_holds == {}
    assert manager.is_timed_preset_active is False


async def test_hold_does_not_override_legacy_pause(hass: HomeAssistant):
    """The last generic release leaves a legacy pause in force; the legacy resume still waits for generic holds"""
    vtherm = _hold_vtherm()
    start = vtherm.now
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 0.25)

    manager.pause_expiration()
    token = await manager.async_hold_preset_expiration("plugin", 20)
    vtherm.now = start + timedelta(seconds=16)
    await manager.async_release_preset_expiration(token)
    assert manager.is_timed_preset_active is True
    assert await manager.refresh_state() is True

    token = await manager.async_hold_preset_expiration("plugin", 20)
    manager.resume_expiration()
    await hass.async_block_till_done()
    assert manager.is_timed_preset_active is True

    await manager.async_release_preset_expiration(token)
    assert manager.is_timed_preset_active is False


async def test_hold_does_not_block_explicit_cancel(hass: HomeAssistant):
    """An explicit cancel ends the timed preset even while held"""
    vtherm = _hold_vtherm()
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 1)
    token = await manager.async_hold_preset_expiration("plugin", 20)

    assert await manager.cancel_timed_preset() is True
    assert manager.is_timed_preset_active is False

    await manager.async_release_preset_expiration(token)
    assert manager.is_timed_preset_active is False


async def test_hold_intention_change_releases_without_synchronous_revert(hass: HomeAssistant):
    """An intention change drops generic holds and defers an elapsed expiration to the event loop"""
    vtherm = _hold_vtherm()
    start = vtherm.now
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 0.25)
    await manager.async_hold_preset_expiration("plugin", 20)
    vtherm.now = start + timedelta(seconds=16)
    vtherm.requested_state.set_preset.reset_mock()
    vtherm.update_states.reset_mock()

    manager.release_expiration_holds_on_intention_change()

    assert manager._expiration_holds == {}
    assert manager.is_timed_preset_active is True
    vtherm.requested_state.set_preset.assert_not_called()
    vtherm.update_states.assert_not_called()

    async_fire_time_changed(hass, vtherm.now)
    await hass.async_block_till_done()
    assert manager.is_timed_preset_active is False


async def test_hold_deferred_expiration_ignores_newer_preset(hass: HomeAssistant):
    """The deferred expiration of an old preset never ends a newer one"""
    vtherm = _hold_vtherm()
    start = vtherm.now
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 0.25)
    old_end_time = manager.timed_preset_end_time
    await manager.async_hold_preset_expiration("plugin", 20)
    vtherm.now = start + timedelta(seconds=16)
    manager.release_expiration_holds_on_intention_change()

    await manager.set_timed_preset(VThermPreset.COMFORT, 10)
    await manager._async_timed_preset_expired(old_end_time)
    async_fire_time_changed(hass, vtherm.now)
    await hass.async_block_till_done()

    assert manager.is_timed_preset_active is True
    assert manager.timed_preset == VThermPreset.COMFORT
    manager.stop_listening()


async def test_hold_stop_listening_cancels_hold_timers(hass: HomeAssistant):
    """Unloading drops every hold and its limit timer"""
    vtherm = _hold_vtherm()
    manager = FeatureTimedPresetManager(vtherm, hass)
    await manager.set_timed_preset(VThermPreset.BOOST, 1)
    token = await manager.async_hold_preset_expiration("plugin", 20)
    cancel_limit = MagicMock(side_effect=manager._expiration_holds[token][1])
    manager._expiration_holds[token] = ("plugin", cancel_limit)

    manager.stop_listening()

    cancel_limit.assert_called_once()
    assert manager._expiration_holds == {}
    assert manager._cancel_timer is None
