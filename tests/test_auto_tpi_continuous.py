"""Test continuous Kext learning in AutoTpiManager."""
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime, timezone, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry

from custom_components.versatile_thermostat.auto_tpi_manager import (
    KINT_WINDOW_MIN_MINUTES,
    AutoTpiManager,
    AutoTpiState,
)

import logging
_LOGGER = logging.getLogger(__name__)

@pytest.fixture
def mock_hass():
    """Mock Home Assistant."""
    hass = MagicMock(spec=HomeAssistant)
    hass.config = MagicMock()
    hass.config.path = MagicMock(return_value="/tmp/test_path")
    hass.loop = MagicMock()
    hass.config_entries = MagicMock()
    return hass

@pytest.fixture
def mock_config_entry():
    """Mock ConfigEntry."""
    entry = MagicMock(spec=ConfigEntry)
    entry.data = {}
    return entry

@pytest.fixture
def mock_store():
    """Mock Storage."""
    with patch("custom_components.versatile_thermostat.auto_tpi_manager.Store") as mock_store_cls:
        store_instance = mock_store_cls.return_value
        store_instance.async_load = AsyncMock(return_value=None)
        store_instance.async_save = AsyncMock()
        yield store_instance

@pytest.fixture
def manager(mock_hass, mock_store, mock_config_entry):
    """Create a manager instance with continuous Kext enabled."""
    return AutoTpiManager(
        hass=mock_hass,
        config_entry=mock_config_entry,
        unique_id="test_id",
        name="test_name",
        cycle_min=5,
        coef_int=0.6,
        coef_ext=0.01,
        heater_heating_time=10,
        continuous_kext=True,
    )

async def test_should_learn_continuous_basics(manager):
    """Test _should_learn basic conditions with Continuous Kext."""
    # Setup state
    manager.state.autolearn_enabled = False
    manager.state.coeff_outdoor_autolearn = 10 # Bootstrapped
    manager.state.last_power = 0.5 # Valid power
    manager.state.consecutive_failures = 0
    manager.state.previous_state = "heat"
    manager.state.last_state = "heat"
    manager.state.last_order = 20.0
    manager._current_temp_out = 0.0 # DeltaOut = 20 > 1.0

    # Should be True
    assert manager._should_learn() is True

async def test_should_learn_continuous_disabled(manager):
    """Continuous Kext does not learn on its own when it is disabled."""
    # every other prerequisite stays eligible so that only the continuous switch decides
    manager.state.autolearn_enabled = False
    manager.state.last_power = 0.5
    manager.state.previous_state = "heat"
    manager.state.last_state = "heat"
    manager.state.last_order = 20.0
    manager._current_temp_out = 0.0
    manager._current_cycle_interrupted = False
    manager._central_boiler_off = False
    manager._current_is_heating_failure = False

    manager._continuous_kext = False
    assert manager._should_learn() is False

    manager._continuous_kext = True
    assert manager._should_learn() is True

async def test_perform_learning_continuous_kext_skips_indoor(manager):
    """Indoor learning stays off when only continuous Kext is active, even across a full eligible window."""
    manager.state.autolearn_enabled = False # Main learning OFF
    manager.state.coeff_indoor_heat = 0.5
    manager.state.coeff_indoor_autolearn = 1
    manager.state.coeff_outdoor_heat = 0.02
    manager.state.coeff_outdoor_autolearn = 10
    manager.state.max_capacity_heat = 2.0
    manager.state.capacity_heat_learn_count = 10

    cycle_min = manager._cycle_min
    # Enough cycles to span a complete Kint window: a window would have learned there
    cycle_count = int(max(KINT_WINDOW_MIN_MINUTES, manager.closed_loop_time_min) / cycle_min) + 2
    start = datetime(2026, 1, 5, 8, 0, tzinfo=timezone.utc)

    with patch("custom_components.versatile_thermostat.auto_tpi_manager.dt_util") as mock_dt:
        for index in range(cycle_count):
            mock_dt.now.return_value = start + timedelta(minutes=cycle_min * index)
            # the room stays far enough below the setpoint for a window to open
            await manager.update(room_temp=19.0, ext_temp=0.0, target_temp=20.0, hvac_mode="heat")
            await manager.on_cycle_started(on_time_sec=150, off_time_sec=150, on_percent=0.5, hvac_mode="heat")

            mock_dt.now.return_value = start + timedelta(minutes=cycle_min * (index + 1))
            manager._current_temp_in = 19.05
            await manager.on_cycle_completed()

            assert manager._kint_window_start is None

    assert manager.state.total_cycles == cycle_count
    assert manager.state.coeff_indoor_heat == 0.5
    assert manager.state.coeff_indoor_autolearn == 1
    assert "learned_indoor" not in manager.state.last_learning_status

async def test_perform_learning_continuous_kext_allows_outdoor(manager):
    """Test that outdoor learning IS performed when only continuous kext is active."""
    manager.state.autolearn_enabled = False # Main learning OFF

    manager.state.last_state = "heat"
    manager.state.last_order = 20.0
    manager.state.last_temp_in = 19.5
    manager.state.coeff_outdoor_heat = 0.01
    manager.state.last_power = 0.5

    current_temp_in = 19.5
    current_temp_out = 0.0
    manager._current_target_temp = 20.0 # Match last_order

    await manager._perform_learning(current_temp_in, current_temp_out)

    assert "learned_outdoor" in manager.state.last_learning_status
    assert manager.state.coeff_outdoor_heat != 0.01

async def test_filtered_state_hides_indoor_counters(manager):
    """Test get_filtered_state hides indoor counters when autolearn is False."""
    manager.state.autolearn_enabled = False
    manager.state.coeff_indoor_autolearn = 100
    manager.state.coeff_outdoor_autolearn = 50

    state = manager.get_filtered_state()

    assert "coeff_indoor_autolearn" not in state
    assert "coeff_outdoor_autolearn" in state

async def test_on_cycle_completed_triggers_perform_learning(manager):
    """Test that on_cycle_completed triggers learning when conditions are met."""
    manager.state.last_state = "heat"
    manager.state.coeff_outdoor_autolearn = 10
    manager.state.previous_state = "heat"
    manager.state.last_order = 20.0
    manager.state.last_power = 0.5

    # Required for validation
    manager.state.max_capacity_heat = 10.0
    manager.state.capacity_heat_learn_count = 10
    manager._current_hvac_mode = "heat"

    manager._current_target_temp = 20.0
    manager._current_temp_in = 19.0
    manager._current_temp_out = 0.0

    # Start a cycle via the new callback mechanism
    start_time = datetime.now(timezone.utc)
    await manager.on_cycle_started(on_time_sec=150, off_time_sec=150, on_percent=0.5, hvac_mode="heat")

    # Backdate cycle_start_date so elapsed >= cycle_min (5 min) when on_cycle_completed is called
    manager.state.cycle_start_date = start_time - timedelta(minutes=5)

    # We patch _perform_learning to verify it is called
    with patch.object(manager, "_perform_learning", wraps=manager._perform_learning) as mock_perform:
        await manager.on_cycle_completed()

        mock_perform.assert_called_once()


async def test_continuous_kext_can_persist_without_main_learning(manager):
    manager.state.autolearn_enabled = False
    manager.state.coeff_outdoor_autolearn = 10
    manager.state.coeff_outdoor_heat = 0.01
    manager.state.last_state = "heat"
    manager.state.previous_state = "heat"
    manager.state.last_order = 20.0
    manager.state.last_power = 0.5
    manager.state.consecutive_failures = 0
    manager._current_temp_out = 0.0
    manager._current_target_temp = 20.0
    manager._last_cycle_power_efficiency = 1.0
    with patch.object(
        manager, "async_update_learning_data", new=AsyncMock()
    ) as persist:
        await manager._learn_kext_continuous(19.0, 0.0)
    persist.assert_awaited_once()
    assert persist.call_args.kwargs["coef_ext"] != 0.01
    assert manager.learning_active is False
