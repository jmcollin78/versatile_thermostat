"""Simulation test for AutoTpiManager to verify multi-cycle behavior and convergence."""
import pytest
import asyncio
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime, timedelta

from custom_components.versatile_thermostat.auto_tpi_manager import (
    AutoTpiManager,
    AutoTpiState,
)
from custom_components.versatile_thermostat.prop_algo_tpi import TpiAlgorithm
from custom_components.versatile_thermostat.const import CONF_TPI_COEF_INT, CONF_TPI_COEF_EXT

class ThermalModel:
    def __init__(self, room_temp, ext_temp, capacity, insulation_loss, time_constant_hours=None):
        self.room_temp = room_temp
        self.ext_temp = ext_temp
        self.capacity = capacity # degrees gained per hour at 100% power
        self.insulation_loss = insulation_loss # degrees lost per hour per degree difference
        self.time_constant_hours = time_constant_hours 
        
    def step(self, on_percent: float, duration_minutes: float):
        dt_h = duration_minutes / 60.0
        heat_gain_rate = self.capacity * on_percent
        heat_loss_rate = self.insulation_loss * (self.room_temp - self.ext_temp)
        net_change_rate = heat_gain_rate - heat_loss_rate
        self.room_temp += net_change_rate * dt_h
        return self.room_temp

STABLE_CYCLES = 10


def _simulation_report(history, count: int = 10) -> str:
    """Describe the last cycles so that a failing assertion shows the trajectory, not only the final value."""
    lines = [f"{'Cycle':<5} | {'RoomT':<8} | {'ExtT':<8} | {'Power%':<8} | {'Kint':<8} | {'Kext':<8} | Status"]
    for cycle, room_temp, ext_temp, power, kint, kext, status in history[-count:]:
        lines.append(f"{cycle:<5} | {room_temp:<8.3f} | {ext_temp:<8.1f} | {power:<8.2f} | {kint:<8.3f} | {kext:<8.3f} | {status}")
    return "\n".join(lines)


@pytest.fixture
def mock_hass():
    hass = MagicMock()
    hass.config.path = MagicMock(return_value="/tmp/test_path")
    hass.loop = asyncio.get_event_loop()
    
    # Avoid RuntimeWarning: coroutine never awaited
    def fake_create_task(coro):
        return hass.loop.create_task(coro)
    hass.async_create_task = MagicMock(side_effect=fake_create_task)
    
    return hass

@pytest.fixture
def mock_config_entry():
    entry = MagicMock()
    entry.data = {}
    return entry

@pytest.fixture
def mock_store():
    with patch("custom_components.versatile_thermostat.auto_tpi_manager.Store") as mock_store_cls:
        store_instance = mock_store_cls.return_value
        store_instance.async_load = AsyncMock(return_value=None)
        store_instance.async_save = AsyncMock()
        yield store_instance

@pytest.mark.asyncio
async def test_auto_tpi_convergence_simulation(mock_hass, mock_store, mock_config_entry):
    """
    Simulate multiple TPI cycles and verify that the algorithm learns and updates coefficients without saturation.
    
    Scenario:
    - Room: 50m3 roughly.
    - Capacity: 5 deg/h
    - Insulation: Loss of 0.1 deg/h per degree delta.
    
    Convergence Target:
    - Kext should converge to Loss_Coef / Capacity = 0.1 / 5.0 = 0.02.
    - Kint should adjust to reach target.
    """
    
    # 1. Physics Constants
    REAL_CAPACITY = 5.0 
    REAL_LOSS_COEF = 0.1 
    
    manager = AutoTpiManager(
        hass=mock_hass,
        config_entry=mock_config_entry,
        unique_id="sim_test",
        name="SimTest",
        cycle_min=10,
        coef_int=0.3, # Start LOW
        coef_ext=0.01, # Start LOW
        heater_heating_time=1,
    )
    # Enable autolearn configuration
    manager.state.autolearn_enabled = True
    manager.state.max_capacity_heat = REAL_CAPACITY 
    
    prop_algo = TpiAlgorithm(
        tpi_coef_int=0.3, 
        tpi_coef_ext=0.01,
        vtherm_entity_id="climate.sim_test"
    )
    
    # Start cold
    model = ThermalModel(room_temp=17.0, ext_temp=5.0, capacity=REAL_CAPACITY, insulation_loss=REAL_LOSS_COEF)
    target_temp = 20.0
    sim_time = datetime(2024, 1, 1, 8, 0, 0)
    
    history = []

    with patch("custom_components.versatile_thermostat.auto_tpi_manager.dt_util") as mock_dt_util:
        
        mock_dt_util.now.side_effect = lambda: sim_time
        mock_dt_util.as_local.side_effect = lambda x: x
        
        async def data_provider():
            await manager.update(
                room_temp=model.room_temp,
                ext_temp=model.ext_temp,
                target_temp=target_temp,
                hvac_mode="heat",
                is_overpowering_detected=False
            )
            
            new_params = await manager.calculate()
            if new_params:
                # Correctly update TpiAlgorithm with new learned coefficients using CONSTANT keys
                kint = new_params.get(CONF_TPI_COEF_INT)
                kext = new_params.get(CONF_TPI_COEF_EXT)
                
                # Check directly vs Manager state to ensure we are in sync
                assert kint == manager.state.coeff_indoor_heat
                assert kext == manager.state.coeff_outdoor_heat

                if kint is not None and kext is not None:
                     prop_algo.update_parameters(tpi_coef_int=kint, tpi_coef_ext=kext)
            
            prop_algo.calculate(
                target_temp=target_temp,
                current_temp=model.room_temp,
                ext_current_temp=model.ext_temp,
                slope=None,
                hvac_mode="heat"
            )
            on_percent = prop_algo.on_percent
            
            return {
                "on_time_sec": on_percent * 600,
                "off_time_sec": (1 - on_percent) * 600,
                "on_percent": on_percent,
                "hvac_mode": "heat"
            }
        
        for i in range(50):
            # Calculate power for this cycle using current state
            cycle_data = await data_provider()
            power = cycle_data["on_percent"]
            on_time_sec = cycle_data["on_time_sec"]
            off_time_sec = cycle_data["off_time_sec"]

            # Start cycle (marks cycle_start_date = sim_time via dt_util.now())
            await manager.on_cycle_started(
                on_time_sec=on_time_sec,
                off_time_sec=off_time_sec,
                on_percent=power,
                hvac_mode="heat",
            )

            # Advance simulation time (end of cycle)
            sim_time += timedelta(minutes=10)

            # Step Physics (Simulate 10 minute cycle)
            model.step(power, 10.0)

            # Update manager with end-of-cycle temperatures so learning sees
            # the post-cycle room temp (mirrors production where control_heating
            # is called at each heartbeat, keeping _current_temp_in up to date)
            await manager.update(
                room_temp=model.room_temp,
                ext_temp=model.ext_temp,
                target_temp=target_temp,
                hvac_mode="heat",
                is_overpowering_detected=False
            )

            # Complete cycle — dt_util.now() now returns sim_time + 10min,
            # so elapsed ≈ cycle_min → valid learning boundary
            await manager.on_cycle_completed()

            history.append(
                (
                    i + 1,
                    model.room_temp,
                    model.ext_temp,
                    power,
                    manager.state.coeff_indoor_heat,
                    manager.state.coeff_outdoor_heat,
                    manager.state.last_learning_status,
                )
            )

            # Perturbation: Drop external temp to force Kext learning
            if i == 30:
                model.ext_temp = 0.0

        final_kext = manager.state.coeff_outdoor_heat
        final_kint = manager.state.coeff_indoor_heat
        report = _simulation_report(history)

        # 1. Kint should have increased to compensate for startup load
        assert final_kint > 0.3, f"Kint should have increased from 0.3, got {final_kint}\n{report}"

        # 2. Kext should have increased towards ideal 0.02
        assert final_kext > 0.01, f"Kext should have increased from 0.01, got {final_kext}\n{report}"

        # Ideal Kext is 0.02. We accept a range.
        assert 0.015 < final_kext < 0.03, f"Kext should be close to 0.02, got {final_kext}\n{report}"

        # 3. Room temp should be stable near target over the last cycles, which
        # also proves the coefficients are not still drifting when the run ends
        final_temps = [row[1] for row in history[-STABLE_CYCLES:]]
        final_kints = [row[4] for row in history[-STABLE_CYCLES:]]
        final_kexts = [row[5] for row in history[-STABLE_CYCLES:]]
        assert all(abs(temp - target_temp) < 0.1 for temp in final_temps), (
            f"Every one of the last {STABLE_CYCLES} cycles should stay within 0.1 deg of {target_temp}, got {final_temps}\n{report}"
        )
        assert max(final_temps) - min(final_temps) < 0.05, (
            f"The room temperature should be steady over the last {STABLE_CYCLES} cycles, got {final_temps}\n{report}"
        )
        assert max(final_kints) - min(final_kints) < 1e-9, (
            f"Kint should be settled over the last {STABLE_CYCLES} cycles, got {final_kints}\n{report}"
        )
        assert max(final_kexts) - min(final_kexts) < 1e-9, (
            f"Kext should be settled over the last {STABLE_CYCLES} cycles, got {final_kexts}\n{report}"
        )


