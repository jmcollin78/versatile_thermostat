# pylint: disable=unused-argument, line-too-long, protected-access, too-many-lines
""" Test the Window management """
import logging
from unittest.mock import AsyncMock, patch, PropertyMock, MagicMock

from homeassistant.components.climate import HVACMode

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.state_manager import StateManager
from custom_components.versatile_thermostat.vtherm_state import VThermState
from custom_components.versatile_thermostat.vtherm_hvac_mode import VThermHvacMode_OFF, VThermHvacMode_HEAT, VThermHvacMode_COOL
from custom_components.versatile_thermostat.vtherm_preset import VThermPreset

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

logging.getLogger().setLevel(logging.DEBUG)


async def test_state_manager_create(
    hass: HomeAssistant,
):
    """Test the StateManager class direclty"""
    state_manager = StateManager()
    assert state_manager is not None
    assert state_manager.current_state == VThermState(hvac_mode=VThermHvacMode_OFF, preset=VThermPreset.NONE, target_temperature=None)
    assert state_manager.requested_state == VThermState(hvac_mode=VThermHvacMode_OFF, preset=VThermPreset.NONE, target_temperature=None)
    assert state_manager.current_state.is_changed is True
    assert state_manager.requested_state.is_changed is True

    assert state_manager.current_state.is_preset_changed is True
    assert state_manager.current_state.is_target_temperature_changed is True
    assert state_manager.current_state.is_hvac_mode_changed is True

    state_manager.current_state.reset_changed()
    assert state_manager.current_state.is_changed is False
    assert state_manager.current_state.is_preset_changed is False
    assert state_manager.current_state.is_target_temperature_changed is False
    assert state_manager.current_state.is_hvac_mode_changed is False

    state_manager.current_state.force_changed()
    assert state_manager.current_state.is_changed is True
    assert state_manager.current_state.is_preset_changed is True
    assert state_manager.current_state.is_target_temperature_changed is True
    assert state_manager.current_state.is_hvac_mode_changed is True

    state_manager.current_state.reset_changed()
    state_manager.current_state.set_hvac_mode(VThermHvacMode_HEAT)
    assert state_manager.current_state.is_changed is True
    assert state_manager.current_state.is_preset_changed is False
    assert state_manager.current_state.is_target_temperature_changed is False
    assert state_manager.current_state.is_hvac_mode_changed is True

    state_manager.current_state.reset_changed()
    state_manager.current_state.set_target_temperature(22)
    assert state_manager.current_state.is_changed is True
    assert state_manager.current_state.is_preset_changed is False
    assert state_manager.current_state.is_target_temperature_changed is True
    assert state_manager.current_state.is_hvac_mode_changed is False

    state_manager.current_state.reset_changed()
    state_manager.current_state.set_preset(VThermPreset.ECO)
    assert state_manager.current_state.is_changed is True
    assert state_manager.current_state.is_preset_changed is True
    assert state_manager.current_state.is_target_temperature_changed is False
    assert state_manager.current_state.is_hvac_mode_changed is False

    json = state_manager.current_state.to_dict()
    assert json == {
       "hvac_mode": str(VThermHvacMode_HEAT),
       "preset": str(VThermPreset.ECO),
       "target_temperature": 22,
    }

    json["hvac_mode"] = str(VThermHvacMode_COOL)
    json["preset"] = str(VThermPreset.BOOST)
    json["target_temperature"] = 24

    restored_state = VThermState.from_dict(json)
    assert restored_state.hvac_mode == VThermHvacMode_COOL
    assert restored_state.preset == VThermPreset.BOOST
    assert restored_state.target_temperature == 24

async def test_vtherm_state_save_and_restor_newfmt(hass: HomeAssistant) -> None:
    """Test saving and restoring the VTherm states with new format"""
    vtherm = BaseThermostat(hass, "unique_id", "name", {})

    # Simulate changing the state
    vtherm.current_state.set_hvac_mode(VThermHvacMode_HEAT)
    vtherm.current_state.set_preset(VThermPreset.ECO)
    vtherm.current_state.set_target_temperature(22)

    vtherm.requested_state.set_hvac_mode(VThermHvacMode_COOL)
    vtherm.requested_state.set_preset(VThermPreset.COMFORT)
    vtherm.requested_state.set_target_temperature(23)

    # Save the state using Home Assistant's state mechanism
    state_dict = {
        "current_state": vtherm.current_state.to_dict(),
        "requested_state": vtherm.requested_state.to_dict(),
        "preset_mode": str(vtherm.current_state.preset),
        "temperature": vtherm.current_state.target_temperature,
    }

    # Simulate what Home Assistant does - store extra state data
    vtherm_restored = BaseThermostat(hass, "unique_id", "name", {})
    mock_state = MagicMock()
    mock_state.state = HVACMode.OFF
    mock_state.attributes = state_dict
    with patch.object(vtherm_restored, 'async_get_last_state', return_value=mock_state):
        # Create a new thermostat instance to simulate restoration
        await vtherm_restored.get_my_previous_state()


    # Check that the current state has been restored
    assert vtherm_restored.current_state.hvac_mode == VThermHvacMode_HEAT
    assert vtherm_restored.current_state.preset == VThermPreset.ECO
    assert vtherm_restored.current_state.target_temperature == 22

    # Check that the requested state has been restored
    assert vtherm_restored.requested_state.hvac_mode == VThermHvacMode_COOL
    assert vtherm_restored.requested_state.preset == VThermPreset.COMFORT
    assert vtherm_restored.requested_state.target_temperature == 23

async def test_vtherm_state_save_and_restor_oldfmt(hass: HomeAssistant) -> None:
    """Test saving and restoring the VTherm states with old format (ie retrocompatibility)"""
    # Save the state using Home Assistant's state mechanism
    state_dict = {
        "preset_mode": "eco",
        "temperature": 22,
    }

    # Simulate what Home Assistant does - store extra state data
    vtherm_restored = BaseThermostat(hass, "unique_id", "name", {})
    mock_state = MagicMock()
    mock_state.attributes = state_dict
    mock_state.state = HVACMode.HEAT
    with patch.object(vtherm_restored, 'async_get_last_state', return_value=mock_state):
        # Create a new thermostat instance to simulate restoration
        await vtherm_restored.get_my_previous_state()

    # Check that the current state has been restored
    assert vtherm_restored.current_state.hvac_mode == VThermHvacMode_HEAT
    assert vtherm_restored.current_state.preset == VThermPreset.ECO
    assert vtherm_restored.current_state.target_temperature == 22

    # Check that the requested state has been restored
    assert vtherm_restored.requested_state.hvac_mode == VThermHvacMode_HEAT
    assert vtherm_restored.requested_state.preset == VThermPreset.ECO
    assert vtherm_restored.requested_state.target_temperature == 22


@pytest.mark.parametrize(
    ("specific_states_reason", "root_reason", "expected_reason"),
    [
        (HVAC_OFF_REASON_WINDOW_DETECTION, HVAC_OFF_REASON_MANUAL, HVAC_OFF_REASON_WINDOW_DETECTION),
        (None, HVAC_OFF_REASON_WINDOW_DETECTION, HVAC_OFF_REASON_WINDOW_DETECTION),
        (None, None, HVAC_OFF_REASON_MANUAL),
    ],
)
async def test_vtherm_restore_hvac_off_reason(
    hass: HomeAssistant,
    specific_states_reason,
    root_reason,
    expected_reason,
) -> None:
    """Restore the HVAC off reason from current or legacy persisted state."""
    attributes = {
        "preset_mode": "eco",
        "temperature": 22,
        "specific_states": {},
    }
    if specific_states_reason is not None:
        attributes["specific_states"][HVAC_OFF_REASON_NAME] = specific_states_reason
    if root_reason is not None:
        attributes[HVAC_OFF_REASON_NAME] = root_reason

    vtherm_restored = BaseThermostat(hass, "unique_id", "name", {})
    mock_state = MagicMock(state=HVACMode.OFF, attributes=attributes)

    with patch.object(vtherm_restored, "async_get_last_state", return_value=mock_state):
        await vtherm_restored.get_my_previous_state()

    assert vtherm_restored.hvac_off_reason == expected_reason


@pytest.mark.parametrize("hidden_preset", [VThermPreset.SAFETY, VThermPreset.POWER])
async def test_init_presets_restores_visible_requested_preset_after_hidden_override(hass: HomeAssistant, hidden_preset: VThermPreset) -> None:
    """Keep the restored user preset when a hidden override was current at shutdown."""
    vtherm = BaseThermostat(hass, "unique_id", "name", {CONF_TEMP_MIN: 7, CONF_TEMP_MAX: 30})
    old_state = MagicMock(
        state=HVACMode.HEAT,
        attributes={
            "current_state": VThermState(VThermHvacMode_HEAT, target_temperature=18, preset=hidden_preset).to_dict(),
            "requested_state": VThermState(VThermHvacMode_HEAT, target_temperature=18, preset=VThermPreset.COMFORT).to_dict(),
        },
    )

    with patch.object(vtherm, "async_get_last_state", return_value=old_state):
        await vtherm.get_my_previous_state()

    await vtherm.init_presets(None)

    assert vtherm.requested_state.preset == VThermPreset.COMFORT
    assert vtherm.current_state.preset == hidden_preset

    await vtherm._state_manager.calculate_current_preset(vtherm)

    assert vtherm.current_state.preset == VThermPreset.COMFORT
    assert vtherm.requested_state.preset == VThermPreset.COMFORT


@pytest.mark.parametrize("hidden_preset", [VThermPreset.SAFETY, VThermPreset.POWER])
async def test_init_presets_does_not_invent_visible_preset_from_hidden_history(hass: HomeAssistant, hidden_preset: VThermPreset) -> None:
    """Do not reapply or infer a visible preset when persisted history is hidden only."""
    vtherm = BaseThermostat(hass, "unique_id", "name", {CONF_TEMP_MIN: 7, CONF_TEMP_MAX: 30})
    vtherm.current_state.set_preset(hidden_preset)
    vtherm.requested_state.set_preset(hidden_preset)

    with patch.object(vtherm, "async_set_preset_mode_internal", new_callable=AsyncMock) as set_preset:
        await vtherm.init_presets(None)

    set_preset.assert_not_awaited()
    assert vtherm.current_state.preset == hidden_preset
    assert vtherm.requested_state.preset == hidden_preset


async def test_vtherm_energy_restore_from_specific_states(hass: HomeAssistant) -> None:
    """Test that energy is properly restored from specific_states (new format)"""
    # Save the state using new format with energy in specific_states
    state_dict = {
        "preset_mode": "eco",
        "temperature": 22,
        "specific_states": {
            "total_energy": 123.456,
        },
    }

    vtherm_restored = BaseThermostat(hass, "unique_id", "name", {})
    mock_state = MagicMock()
    mock_state.attributes = state_dict
    mock_state.state = HVACMode.HEAT
    with patch.object(vtherm_restored, "async_get_last_state", return_value=mock_state):
        await vtherm_restored.get_my_previous_state()

    # Check that energy has been restored from specific_states (rounded to 2 decimals by total_energy property)
    assert vtherm_restored.total_energy == 123.46


async def test_vtherm_energy_restore_from_root_level(hass: HomeAssistant) -> None:
    """Test that energy is properly restored from root level (old format for backward compatibility)"""
    # Save the state using old format with energy at root level
    state_dict = {
        "preset_mode": "eco",
        "temperature": 22,
        "total_energy": 789.012,
    }

    vtherm_restored = BaseThermostat(hass, "unique_id", "name", {})
    mock_state = MagicMock()
    mock_state.attributes = state_dict
    mock_state.state = HVACMode.HEAT
    with patch.object(vtherm_restored, "async_get_last_state", return_value=mock_state):
        await vtherm_restored.get_my_previous_state()

    # Check that energy has been restored from root level (rounded to 2 decimals by total_energy property)
    assert vtherm_restored.total_energy == 789.01


async def test_vtherm_energy_restore_from_kilowatt_hours_is_converted_once(
    hass: HomeAssistant,
) -> None:
    """A kWh state is normalized once to Wh and remains displayable as kWh."""
    state_dict = {
        "preset_mode": "eco",
        "temperature": 22,
        "specific_states": {"total_energy": 123.456},
    }
    vtherm_restored = BaseThermostat(
        hass,
        "unique_id",
        "name",
        {CONF_POWER_UNIT: POWER_UNIT_KILO_WATT},
    )
    mock_state = MagicMock()
    mock_state.attributes = state_dict
    mock_state.state = HVACMode.HEAT

    with patch.object(vtherm_restored, "async_get_last_state", return_value=mock_state):
        await vtherm_restored.get_my_previous_state()
        assert vtherm_restored._total_energy == 123456.0
        assert (
            vtherm_restored.power_manager.from_watts(
                vtherm_restored.total_energy,
                vtherm_restored.power_manager.power_unit,
            )
            == 123.456
        )

        await vtherm_restored.get_my_previous_state()

    assert vtherm_restored._total_energy == 123456.0


@pytest.mark.parametrize(
    "specific_states, configuration, expected_energy_wh, should_persist",
    [
        ({"total_energy": 100, "total_energy_unit": POWER_UNIT_WATT}, {}, 100, True),
        ({"total_energy": 100, "total_energy_unit": POWER_UNIT_KILO_WATT}, {}, 100000, False),
        ({"total_energy": 100}, {CONF_POWER_UNIT: POWER_UNIT_WATT}, 100, True),
    ],
)
async def test_vtherm_energy_restore_keeps_the_previously_persisted_unit(
    hass: HomeAssistant,
    specific_states,
    configuration,
    expected_energy_wh,
    should_persist,
) -> None:
    """Changing the configured unit must not reinterpret historical energy."""
    vtherm_restored = BaseThermostat(
        hass,
        "unique_id",
        "name",
        {CONF_POWER_UNIT: POWER_UNIT_KILO_WATT},
    )
    mock_state = MagicMock()
    mock_state.attributes = {
        "preset_mode": "eco",
        "temperature": 22,
        "specific_states": specific_states,
        "configuration": configuration,
    }
    mock_state.state = HVACMode.HEAT

    with patch.object(vtherm_restored, "async_get_last_state", return_value=mock_state):
        await vtherm_restored.get_my_previous_state()

    assert vtherm_restored.total_energy == expected_energy_wh
    assert vtherm_restored._energy_unit_needs_persistence is should_persist


async def test_vtherm_energy_unit_is_rewritten_after_loading(hass: HomeAssistant) -> None:
    """A restored energy unit mismatch is persisted immediately after startup."""
    vtherm_restored = BaseThermostat(hass, "unique_id", "name", {})
    vtherm_restored._energy_unit_needs_persistence = True

    with (
        patch.object(vtherm_restored, "update_custom_attributes") as update_attributes,
        patch.object(vtherm_restored, "async_write_ha_state") as write_state,
    ):
        vtherm_restored._persist_energy_unit_if_needed()

    update_attributes.assert_called_once()
    write_state.assert_called_once()
    assert vtherm_restored._energy_unit_needs_persistence is False


async def test_vtherm_energy_restore_invalid_unit_uses_configured_unit(
    hass: HomeAssistant,
) -> None:
    """An invalid persisted energy unit cannot corrupt a kW VTherm value."""
    vtherm_restored = BaseThermostat(
        hass,
        "unique_id",
        "name",
        {CONF_POWER_UNIT: POWER_UNIT_KILO_WATT},
    )
    mock_state = MagicMock()
    mock_state.attributes = {
        "preset_mode": "eco",
        "temperature": 22,
        "specific_states": {"total_energy": 12.5, "total_energy_unit": "invalid"},
    }
    mock_state.state = HVACMode.HEAT

    with patch.object(vtherm_restored, "async_get_last_state", return_value=mock_state):
        await vtherm_restored.get_my_previous_state()

    assert vtherm_restored.total_energy == 12500
    assert vtherm_restored._energy_unit_needs_persistence is True


async def test_vtherm_energy_restore_default_zero(hass: HomeAssistant) -> None:
    """Test that energy defaults to 0 when not present in saved state"""
    # Save the state without energy
    state_dict = {
        "preset_mode": "eco",
        "temperature": 22,
    }

    vtherm_restored = BaseThermostat(hass, "unique_id", "name", {})
    mock_state = MagicMock()
    mock_state.attributes = state_dict
    mock_state.state = HVACMode.HEAT
    with patch.object(vtherm_restored, "async_get_last_state", return_value=mock_state):
        await vtherm_restored.get_my_previous_state()

    # Check that energy defaults to 0
    assert vtherm_restored.total_energy == 0


@pytest.mark.parametrize(
    "is_over_climate,requested_hvac_mode,current_hvac_mode,last_central_mode,window_action,is_safety_detected,safety_default_percent,is_window_detected,is_auto_stop_detected,expected_result, expected_hvac_mode,expected_hvac_off_reason",
    # fmt: off
    [
        # Normal case -> no change
        # is_over_climate | requested_hvac_mode  | current_hvac_mode    | last_central_mode     | window_action         | is_safety_detected | safety_default_percent | is_window_detected | is_auto_stop_detected | expected_result | expected_hvac_mode | expected_hvac_off_reason
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   False,               0.1,                     False,               False,                  False,            VThermHvacMode_HEAT,     None),
        # Safety detected with over_climate=False et safety_default_percent=0 -> mode OFF
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   True,                0.0,                     False,               False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_SAFETY),
        # Safety detected with over_climate=False et safety_default_percent=10 -> mode HEAT
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   True,                0.1,                     False,               False,                  False,            VThermHvacMode_HEAT,     None),
        # Safety detected with over_climate=True -> mode OFF
        (True,              VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   True,                0.1,                     False,               False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_SAFETY),
        # Window detected and window_action = OFF and hvac_mode is HEAT -> mode OFF
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   False,               0.0,                     True,                False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_WINDOW_DETECTION),
        # Window detected and window_action = FAN_ONLY and hvac_mode is HEAT -> mode COOL
        (False,             VThermHvacMode_COOL,   VThermHvacMode_COOL,   CENTRAL_MODE_AUTO,      CONF_WINDOW_FAN_ONLY,   False,               0.0,                     True,                False,                  True,             VThermHvacMode_FAN_ONLY, None),
        # auto_start_stop_manager detected and hvac_mode is HEAT -> mode OFF
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               True,                   True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_AUTO_START_STOP),
        # auto_start_stop_manager detected and hvac_mode is OFF -> mode OFF but no hvac_off_reason
        (False,             VThermHvacMode_OFF,    VThermHvacMode_OFF,    CENTRAL_MODE_AUTO,      CONF_WINDOW_FAN_ONLY,   False,               0.0,                     False,               True,                   False,            VThermHvacMode_OFF,      HVAC_OFF_REASON_MANUAL),
        # last_central_mode is CENTRAL_MODE_COOL_ONLY and we are not Cooling
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_COOL_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  True,             VThermHvacMode_COOL,     None),
        # last_central_mode is CENTRAL_MODE_COOL_ONLY and we are COOLing
        (False,             VThermHvacMode_COOL,   VThermHvacMode_COOL,   CENTRAL_MODE_COOL_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  False,            VThermHvacMode_COOL,     None),
        # last_central_mode is CENTRAL_MODE_COOL_ONLY and we are OFF
        (False,             VThermHvacMode_OFF,   VThermHvacMode_OFF,     CENTRAL_MODE_COOL_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  False,            VThermHvacMode_OFF,      HVAC_OFF_REASON_MANUAL),
        # last_central_mode is CENTRAL_MODE_HEAT_ONLY and we are not Heating
        (False,             VThermHvacMode_COOL,   VThermHvacMode_COOL,   CENTRAL_MODE_HEAT_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  True,             VThermHvacMode_HEAT,     None),
        # last_central_mode is CENTRAL_MODE_HEAT_ONLY and we are Heating
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_HEAT_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  False,            VThermHvacMode_HEAT,     None),
        # last_central_mode is CENTRAL_MODE_HEAT_ONLY and we are OFF
        (False,             VThermHvacMode_OFF,   VThermHvacMode_OFF,     CENTRAL_MODE_HEAT_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  False,            VThermHvacMode_OFF,      HVAC_OFF_REASON_MANUAL),
        # last_central_mode is CENTRAL_MODE_FROST_PROTECTION and we are COOLing
        (False,             VThermHvacMode_COOL,   VThermHvacMode_COOL,   CENTRAL_MODE_FROST_PROTECTION, CONF_WINDOW_TURN_OFF,   False,        0.0,                     False,               False,                  True,             VThermHvacMode_HEAT,     None),
        # last_central_mode is CENTRAL_MODE_FROST_PROTECTION and we are Heating
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_FROST_PROTECTION, CONF_WINDOW_TURN_OFF,   False,        0.0,                     False,               False,                  False,            VThermHvacMode_HEAT,     None),
        # last_central_mode is CENTRAL_MODE_FROST_PROTECTION and we are OFF
        (False,             VThermHvacMode_OFF,   VThermHvacMode_OFF,     CENTRAL_MODE_FROST_PROTECTION, CONF_WINDOW_TURN_OFF,   False,        0.0,                     False,               False,                  False,            VThermHvacMode_OFF,      HVAC_OFF_REASON_MANUAL),
        # last_central_mode is STOPPED and we are HEATING -> OFF
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_STOPPED,   CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_CENTRAL_MODE),
        # last_central_mode is STOPPED and we are OFF -> no change
        (False,             VThermHvacMode_OFF,   VThermHvacMode_OFF,     CENTRAL_MODE_STOPPED,   CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  False,            VThermHvacMode_OFF,      HVAC_OFF_REASON_CENTRAL_MODE),

        # is_over_climate | requested_hvac_mode  | current_hvac_mode    | last_central_mode     | window_action         | is_safety_detected | safety_default_percent | is_window_detected | is_auto_stop_detected | expected_result | expected_hvac_mode | expected_hvac_off_reason
        # Window detected and window_action = FAN_ONLY but FAN_ONLY not supported -> mode OFF
        # Not tested cause FAN_ONLY is supported
        # (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_FAN_ONLY,   False,               0.0,                     True,                False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_WINDOW_DETECTION),
        # Safety detected with over_climate=False et safety_default_percent=10 AND window detected -> Safety has priority, mode HEAT
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   True,                0.1,                     True,                False,                  True,            VThermHvacMode_OFF,      HVAC_OFF_REASON_WINDOW_DETECTION),
        # Safety detected with over_climate=True AND window detected -> Safety has priority, mode OFF
        (True,              VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   True,                0.1,                     True,                False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_SAFETY),
        # Safety detected AND auto_start_stop detected -> Safety has priority
        (True,              VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   True,                0.1,                     False,               True,                   True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_SAFETY),
        # Window detected AND auto_start_stop detected -> Window has priority
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   False,               0.0,                     True,                True,                   True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_WINDOW_DETECTION),
        # Safety detected AND window detected AND auto_start_stop detected -> Safety has priority
        (True,              VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_AUTO,      CONF_WINDOW_TURN_OFF,   True,                0.1,                     True,                True,                   True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_SAFETY),
        # Central mode STOPPED has priority over all other conditions
        (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_STOPPED,   CONF_WINDOW_TURN_OFF,   True,                0.1,                     True,                True,                   True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_CENTRAL_MODE),
        # Not tested cause COOL is supported
        # last_central_mode is CENTRAL_MODE_COOL_ONLY but COOL mode not supported -> OFF
        # (False,             VThermHvacMode_HEAT,   VThermHvacMode_HEAT,   CENTRAL_MODE_COOL_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_CENTRAL_MODE),
        # last_central_mode is CENTRAL_MODE_HEAT_ONLY but HEAT mode not supported -> OFF
        # (False,             VThermHvacMode_COOL,   VThermHvacMode_COOL,   CENTRAL_MODE_HEAT_ONLY, CONF_WINDOW_TURN_OFF,   False,               0.0,                     False,               False,                  True,             VThermHvacMode_OFF,      HVAC_OFF_REASON_CENTRAL_MODE),
        # last_central_mode is CENTRAL_MODE_FROST_PROTECTION but FROST preset not supported -> OFF
        # (False,             VThermHvacMode_COOL,   VThermHvacMode_COOL,   CENTRAL_MODE_FROST_PROTECTION, CONF_WINDOW_TURN_OFF,   False,        0.0,                     False,               False,                  True,             VThermHvacMode_OFF,     None),
        ],
    # fmt: on
)
async def test_state_manager_calculate_hvac_mode(
    hass: HomeAssistant,
    is_over_climate: bool,
    requested_hvac_mode: VThermHvacMode,
    current_hvac_mode: VThermHvacMode,
    last_central_mode: str,
    window_action: str,
    is_safety_detected: bool,
    safety_default_percent: float,
    is_window_detected: bool,
    is_auto_stop_detected: bool,
    expected_result: bool,
    expected_hvac_mode: VThermHvacMode,
    expected_hvac_off_reason: str,
) -> None:
    """Test the state manager's HVAC mode calculation with various parameters."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).is_over_climate = PropertyMock(return_value=is_over_climate)
    type(fake_vtherm).is_active_in_safety_mode = PropertyMock(return_value=not is_over_climate)
    type(fake_vtherm).vtherm_hvac_modes = PropertyMock(return_value=[VThermHvacMode_HEAT, VThermHvacMode_COOL, VThermHvacMode_OFF, VThermHvacMode_FAN_ONLY])
    type(fake_vtherm).vtherm_preset_modes = PropertyMock(return_value=[VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.NONE, VThermPreset.FROST, VThermPreset.BOOST])
    type(fake_vtherm).is_sleeping = PropertyMock(return_value=False)
    type(fake_vtherm).hvac_off_reason = PropertyMock(return_value=None)

    # Mock set_hvac_off_reason method
    fake_vtherm.set_hvac_off_reason = MagicMock()

    state_manager = StateManager()
    state_manager.requested_state.set_state(hvac_mode=requested_hvac_mode, preset=VThermPreset.ECO, target_temperature=22)
    state_manager.current_state.set_state(hvac_mode=current_hvac_mode, preset=VThermPreset.ECO, target_temperature=22)
    state_manager.requested_state.reset_changed()
    state_manager.current_state.reset_changed()

    type(fake_vtherm).last_central_mode = PropertyMock(return_value=last_central_mode)

    fake_vtherm.safety_manager = MagicMock()
    type(fake_vtherm.safety_manager).is_safety_detected = PropertyMock(return_value=is_safety_detected)
    type(fake_vtherm.safety_manager).safety_default_on_percent = PropertyMock(return_value=safety_default_percent)

    fake_vtherm.window_manager = MagicMock()
    type(fake_vtherm.window_manager).is_window_detected = PropertyMock(return_value=is_window_detected)
    type(fake_vtherm.window_manager).window_action = PropertyMock(return_value=window_action)

    fake_vtherm.auto_start_stop_manager = MagicMock()
    type(fake_vtherm.auto_start_stop_manager).is_auto_stop_detected = PropertyMock(return_value=is_auto_stop_detected)
    ret = await state_manager.calculate_current_hvac_mode(fake_vtherm)
    assert ret is expected_result

    assert state_manager.current_state.hvac_mode == expected_hvac_mode

    if expected_hvac_off_reason is not None:
        fake_vtherm.set_hvac_off_reason.assert_called_with(expected_hvac_off_reason)
    else:
        fake_vtherm.set_hvac_off_reason.assert_not_called()


async def test_state_manager_overpowering_prevents_auto_stop_off(hass: HomeAssistant) -> None:
    """When overpowering is active, auto_start_stop must not override effective HVAC mode to OFF."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).is_over_climate = PropertyMock(return_value=True)
    type(fake_vtherm).vtherm_hvac_modes = PropertyMock(return_value=[VThermHvacMode_HEAT, VThermHvacMode_OFF])
    type(fake_vtherm).vtherm_preset_modes = PropertyMock(return_value=[VThermPreset.BOOST])
    type(fake_vtherm).is_sleeping = PropertyMock(return_value=False)
    type(fake_vtherm).hvac_off_reason = PropertyMock(return_value=None)
    type(fake_vtherm).is_inhibited = PropertyMock(return_value=False)
    type(fake_vtherm).is_overpowering_detected = PropertyMock(return_value=True)
    type(fake_vtherm).last_central_mode = PropertyMock(return_value=CENTRAL_MODE_AUTO)
    fake_vtherm.set_hvac_off_reason = MagicMock()
    fake_vtherm.set_hvac_mode_reason = MagicMock()

    fake_vtherm.safety_manager = MagicMock()
    type(fake_vtherm.safety_manager).is_safety_detected = PropertyMock(return_value=False)
    fake_vtherm.window_manager = MagicMock()
    type(fake_vtherm.window_manager).is_window_detected = PropertyMock(return_value=False)
    fake_vtherm.auto_start_stop_manager = MagicMock()
    type(fake_vtherm.auto_start_stop_manager).is_auto_stop_detected = PropertyMock(return_value=True)
    type(fake_vtherm.auto_start_stop_manager).stop_mode = PropertyMock(return_value=VThermHvacMode_OFF)

    state_manager = StateManager()
    state_manager.requested_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=VThermPreset.BOOST, target_temperature=21.5)
    state_manager.current_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=VThermPreset.POWER, target_temperature=13.0)
    state_manager.requested_state.reset_changed()
    state_manager.current_state.reset_changed()

    changed = await state_manager.calculate_current_hvac_mode(fake_vtherm)
    assert changed is False
    assert state_manager.current_state.hvac_mode == VThermHvacMode_HEAT


@pytest.mark.parametrize(
    "current_hvac_mode,requested_preset,current_preset,is_overpowering_detected,is_safety_detected,last_central_mode,expected_result,expected_preset,expected_temperature_reason",
    # fmt: off
    [
        # Normal case -> no change
        # current_hvac_mode | requested_preset  | current_preset   | is_overpowering_detected | is_safety_detected | last_central_mode          | expected_result | expected_preset | expected_temperature_reason
        (VThermHvacMode_HEAT, VThermPreset.ECO,   VThermPreset.ECO,  False,                     False,               CENTRAL_MODE_AUTO,           False,            VThermPreset.ECO,   None),
        # Change preset -> change expected
        (VThermHvacMode_HEAT, VThermPreset.BOOST, VThermPreset.ECO,  False,                     False,               CENTRAL_MODE_AUTO,           True,             VThermPreset.BOOST, None),
        # Overpowering detected and hvac_mode != OFF -> preset POWER
        (VThermHvacMode_HEAT, VThermPreset.ECO,   VThermPreset.ECO,  True,                      False,               CENTRAL_MODE_AUTO,           True,             VThermPreset.POWER, MSG_TARGET_TEMP_POWER),
        # Overpowering detected but hvac_mode = OFF -> no change (preset stays requested)
        (VThermHvacMode_OFF,  VThermPreset.ECO,   VThermPreset.ECO,  True,                      False,               CENTRAL_MODE_AUTO,           False,            VThermPreset.ECO,   None),
        # Safety detected and hvac_mode != OFF -> preset SAFETY
        (VThermHvacMode_HEAT, VThermPreset.ECO,   VThermPreset.ECO,  False,                     True,                CENTRAL_MODE_AUTO,           True,             VThermPreset.SAFETY, None),
        # Safety detected but hvac_mode = OFF -> no change (preset stays requested)
        (VThermHvacMode_OFF,  VThermPreset.ECO,   VThermPreset.ECO,  False,                     True,                CENTRAL_MODE_AUTO,           False,            VThermPreset.ECO,   None),
        # Overpowering has priority over safety
        (VThermHvacMode_HEAT, VThermPreset.ECO,   VThermPreset.ECO,  True,                      True,                CENTRAL_MODE_AUTO,           True,             VThermPreset.POWER, MSG_TARGET_TEMP_POWER),
        # Central mode FROST_PROTECTION and hvac_mode = HEAT -> preset FROST
        (VThermHvacMode_HEAT, VThermPreset.ECO,   VThermPreset.ECO,  False,                     False,               CENTRAL_MODE_FROST_PROTECTION, True,           VThermPreset.FROST, MSG_TARGET_TEMP_CENTRAL_MODE),
        # Central mode FROST_PROTECTION but hvac_mode != HEAT -> no FROST preset
        (VThermHvacMode_COOL, VThermPreset.ECO,   VThermPreset.ECO,  False,                     False,               CENTRAL_MODE_FROST_PROTECTION, False,          VThermPreset.ECO,   None),
        # Central mode FROST_PROTECTION but hvac_mode = OFF -> no FROST preset
        (VThermHvacMode_OFF,  VThermPreset.ECO,   VThermPreset.ECO,  False,                     False,               CENTRAL_MODE_FROST_PROTECTION, False,          VThermPreset.ECO,   None),
    ],
    # fmt: on
)
async def test_state_manager_calculate_current_preset(
    hass: HomeAssistant,
    current_hvac_mode: VThermHvacMode,
    requested_preset: VThermPreset,
    current_preset: VThermPreset,
    is_overpowering_detected: bool,
    is_safety_detected: bool,
    last_central_mode: str,
    expected_result: bool,
    expected_preset: VThermPreset,
    expected_temperature_reason: str,
) -> None:
    """Test the state manager's preset calculation with various parameters."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).vtherm_hvac_mode = PropertyMock(return_value=current_hvac_mode)
    type(fake_vtherm).vtherm_preset_modes = PropertyMock(
        return_value=[VThermPreset.ECO, VThermPreset.COMFORT, VThermPreset.NONE, VThermPreset.FROST, VThermPreset.BOOST, VThermPreset.POWER, VThermPreset.SAFETY]
    )
    # Mock set_temperature_reason method
    fake_vtherm.set_temperature_reason = MagicMock()

    state_manager = StateManager()
    state_manager.requested_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=requested_preset, target_temperature=22)
    state_manager.current_state.set_state(hvac_mode=current_hvac_mode, preset=current_preset, target_temperature=22)
    state_manager.requested_state.reset_changed()
    state_manager.current_state.reset_changed()

    type(fake_vtherm).last_central_mode = PropertyMock(return_value=last_central_mode)

    # Mock power manager
    fake_vtherm.power_manager = MagicMock()
    type(fake_vtherm.power_manager).is_overpowering_detected = PropertyMock(return_value=is_overpowering_detected)

    # Mock safety manager
    fake_vtherm.safety_manager = MagicMock()
    type(fake_vtherm.safety_manager).is_safety_detected = PropertyMock(return_value=is_safety_detected)

    # Mock timed preset manager (not active by default)
    fake_vtherm.timed_preset_manager = MagicMock()
    type(fake_vtherm.timed_preset_manager).is_timed_preset_active = PropertyMock(return_value=False)
    type(fake_vtherm.timed_preset_manager).timed_preset = PropertyMock(return_value=None)

    ret = await state_manager.calculate_current_preset(fake_vtherm)
    assert ret is expected_result
    assert state_manager.current_state.preset == expected_preset

    if expected_temperature_reason is not None:
        fake_vtherm.set_temperature_reason.assert_called_with(expected_temperature_reason)


@pytest.mark.parametrize(
    ("timed_preset", "expected_preset"),
    [(VThermPreset.COMFORT, VThermPreset.COMFORT), (None, VThermPreset.ECO)],
    ids=["timed-preset-active", "timed-preset-inactive"],
)
async def test_state_manager_timed_preset_when_effective_hvac_mode_is_off(
    hass: HomeAssistant, timed_preset: VThermPreset | None, expected_preset: VThermPreset
) -> None:
    """The timed preset remains effective in OFF mode and desired state otherwise applies."""
    state_manager = StateManager()
    state_manager.requested_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=VThermPreset.ECO, target_temperature=22)
    state_manager.current_state.set_state(hvac_mode=VThermHvacMode_OFF, preset=VThermPreset.ECO, target_temperature=22)
    state_manager.current_state.reset_changed()

    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).last_central_mode = PropertyMock(return_value=CENTRAL_MODE_AUTO)
    fake_vtherm.set_temperature_reason = MagicMock()
    fake_vtherm.power_manager = MagicMock()
    type(fake_vtherm.power_manager).is_overpowering_detected = PropertyMock(return_value=False)
    fake_vtherm.safety_manager = MagicMock()
    type(fake_vtherm.safety_manager).is_safety_detected = PropertyMock(return_value=False)
    fake_vtherm.timed_preset_manager = MagicMock()
    type(fake_vtherm.timed_preset_manager).is_timed_preset_active = PropertyMock(return_value=timed_preset is not None)
    type(fake_vtherm.timed_preset_manager).timed_preset = PropertyMock(return_value=timed_preset)

    changed = await state_manager.calculate_current_preset(fake_vtherm)

    assert state_manager.current_state.preset == expected_preset
    assert state_manager.requested_state.preset == VThermPreset.ECO
    assert changed is (timed_preset is not None)


@pytest.mark.parametrize(
    "current_preset,requested_temp,current_temp,is_window_detected,window_action,is_absence_detected,is_motion_detected,motion_preset,ac_mode,expected_result,expected_temp,expected_temperature_reason",
    # fmt: off
    [
        # Normal case -> no change (requested temp is used)
        # current_preset | requested_temp | current_temp | is_window_detected | window_action         | is_absence_detected | is_motion_detected | motion_preset      | ac_mode | expected_result | expected_temp | expected_temperature_reason
        (VThermPreset.ECO, 22.0,            20.0,          False,               CONF_WINDOW_TURN_OFF, False,                  False,               VThermPreset.ECO,   False,      True,             18.0,         None),  # ECO temp
        # Window detected with FROST action -> use FROST temp
        (VThermPreset.ECO, 22.0,            20.0,          True,                CONF_WINDOW_FROST_TEMP, False,                False,               VThermPreset.ECO,   False,      True,             7.0,          MSG_TARGET_TEMP_WINDOW_FROST),   # FROST temp
        # Window detected with ECO action -> use ECO temp
        (VThermPreset.ECO, 22.0,            20.0,          True,                CONF_WINDOW_ECO_TEMP, False,                  False,               VThermPreset.ECO,   False,      True,             18.0,         MSG_TARGET_TEMP_WINDOW_ECO),  # ECO temp
        # Window detected with TURN_OFF action -> no temperature change from window
        (VThermPreset.ECO, 22.0,            20.0,          True,                CONF_WINDOW_TURN_OFF, False,                  False,               VThermPreset.ECO,   False,      True,             18.0,         None),  # ECO temp
        # Absence detected -> use preset temperature (away mode)
        (VThermPreset.ECO, 22.0,            20.0,          False,               CONF_WINDOW_TURN_OFF, True,                   False,               VThermPreset.ECO,   False,      True,             16.0,         MSG_TARGET_TEMP_ABSENCE_DETECTED),  # ECO_AWAY temp
        # Motion detected with ACTIVITY preset -> use motion preset temp
        (VThermPreset.ACTIVITY, 22.0,       20.0,          False,               CONF_WINDOW_TURN_OFF, False,                  True,                VThermPreset.BOOST, False,      True,             23.0,         MSG_TARGET_TEMP_ACTIVITY_DETECTED),  # Boost temp
        # Motion detected but not ACTIVITY preset -> no motion impact
        (VThermPreset.ECO, 22.0,            20.0,          False,               CONF_WINDOW_TURN_OFF, False,                  True,                VThermPreset.ECO,   False,      True,             18.0,         None),  # ECO temp
        # No preset, use requested temp directly
        (VThermPreset.NONE, 22.0,           20.0,          False,               CONF_WINDOW_TURN_OFF, False,                  False,               None,               False,      True,             22.0,         None),  # Requested temp
        # No preset, no requested temp, AC mode -> use max temp
        (VThermPreset.NONE, None,           20.0,          False,               CONF_WINDOW_TURN_OFF, False,                  False,               None,               True,       True,             35.0,         None),  # Max temp (AC)
        # No preset, no requested temp, heating mode -> use min temp
        (VThermPreset.NONE, None,           20.0,          False,               CONF_WINDOW_TURN_OFF, False,                  False,               None,               False,      True,             7.0,          None),   # Min temp
        # Window has priority over absence
        (VThermPreset.ECO, 22.0,            20.0,          True,                CONF_WINDOW_ECO_TEMP, True,                   False,               VThermPreset.ECO,   False,      True,             16.0,         MSG_TARGET_TEMP_WINDOW_ECO),  # ECO temp away (window priority)
        # Window has priority over motion
        (VThermPreset.ACTIVITY, 22.0,       20.0,          True,                CONF_WINDOW_FROST_TEMP, False,                True,                VThermPreset.FROST, False,      True,             7.0,          MSG_TARGET_TEMP_WINDOW_FROST),   # FROST temp (window priority)
        # Absence has priority over motion
        (VThermPreset.ACTIVITY, 22.0,       20.0,          False,               CONF_WINDOW_TURN_OFF, True,                   True,                VThermPreset.COMFORT,   False,  True,             16.1,         MSG_TARGET_TEMP_ACTIVITY_DETECTED),  # Motion COMFORT_AWAY temp
        # SAFETY preset -> use requested preset temp
        (VThermPreset.SAFETY, 22.0,         20.0,          False,               CONF_WINDOW_TURN_OFF, False,                  False,               VThermPreset.ECO,   False,      True,             18.0,         None),  # ECO temp (hard coded in test as requested_preset)
        # No change case -> same temp
        (VThermPreset.ECO, 18.0,            18.0,          False,               CONF_WINDOW_TURN_OFF, False,                  False,               VThermPreset.ECO,   False,      False,            18.0,         None),  # No change
    ],
    # fmt: on
)
async def test_state_manager_calculate_current_target_temperature(
    hass: HomeAssistant,
    current_preset: VThermPreset,
    requested_temp: float,
    current_temp: float,
    is_window_detected: bool,
    window_action: str,
    is_absence_detected: bool,
    is_motion_detected: bool,
    motion_preset: VThermPreset,
    ac_mode: bool,
    expected_result: bool,
    expected_temp: float,
    expected_temperature_reason: str,
) -> None:
    """Test the state manager's target temperature calculation with various parameters."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).vtherm_preset_mode = PropertyMock(return_value=current_preset)
    type(fake_vtherm).ac_mode = PropertyMock(return_value=ac_mode)
    type(fake_vtherm).min_temp = 7
    type(fake_vtherm).max_temp = 35

    # Mock set_temperature_reason method
    fake_vtherm.set_temperature_reason = MagicMock()

    # Mock find_preset_temp method with predefined temperatures
    def mock_find_preset_temp(preset):
        preset_temps = {
            VThermPreset.ECO: 18.0,
            VThermPreset.COMFORT: 21.0,
            VThermPreset.BOOST: 23.0,
            VThermPreset.FROST: 7.0,
        }
        preset_temps_away = {
            VThermPreset.ECO: 16.0,
            VThermPreset.COMFORT: 16.1,
            VThermPreset.BOOST: 16.2,
            VThermPreset.FROST: 7.0,  # doesn't exists normally but needed for test
        }

        if preset == VThermPreset.SAFETY:
            raise ValueError("Safety preset is not allowed")

        if is_absence_detected:
            return preset_temps_away.get(preset, 20.0)
        else:
            return preset_temps.get(preset, 20.0)

    fake_vtherm.find_preset_temp = MagicMock(side_effect=mock_find_preset_temp)

    # Mock is_preset_configured method
    fake_vtherm.is_preset_configured = MagicMock(return_value=True)

    state_manager = StateManager()
    state_manager.requested_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=VThermPreset.ECO, target_temperature=requested_temp)
    state_manager.current_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=current_preset, target_temperature=current_temp)
    state_manager.requested_state.reset_changed()
    state_manager.current_state.reset_changed()

    # Mock window manager
    fake_vtherm.window_manager = MagicMock()
    type(fake_vtherm.window_manager).is_window_detected = PropertyMock(return_value=is_window_detected)
    type(fake_vtherm.window_manager).window_action = PropertyMock(return_value=window_action)

    # Mock presence manager
    fake_vtherm.presence_manager = MagicMock()
    type(fake_vtherm.presence_manager).is_absence_detected = PropertyMock(return_value=is_absence_detected)

    # Mock motion manager
    fake_vtherm.motion_manager = MagicMock()
    type(fake_vtherm.motion_manager).is_motion_detected = PropertyMock(return_value=is_motion_detected)
    fake_vtherm.motion_manager.get_current_motion_preset = MagicMock(return_value=motion_preset)

    ret = await state_manager.calculate_current_target_temperature(fake_vtherm)
    assert ret is expected_result
    assert state_manager.current_state.target_temperature == expected_temp

    if expected_temperature_reason is not None:
        fake_vtherm.set_temperature_reason.assert_called_with(expected_temperature_reason)
    else:
        fake_vtherm.set_temperature_reason.assert_not_called()


@pytest.mark.parametrize(
    ("have_valve_regulation", "has_sync_entities", "safety_default_percent", "expected_changed", "expected_hvac_mode", "expected_off_reason"),
    [
        (False, False, 0.1, True, VThermHvacMode_OFF, HVAC_OFF_REASON_SAFETY),
        (True, False, 0.1, False, VThermHvacMode_HEAT, None),
        (True, False, 0.0, True, VThermHvacMode_OFF, HVAC_OFF_REASON_SAFETY),
        (False, True, 0.1, False, VThermHvacMode_HEAT, None),
        (False, True, 0.0, True, VThermHvacMode_OFF, HVAC_OFF_REASON_SAFETY),
    ],
)
async def test_state_manager_safety_over_climate_modes(
    hass: HomeAssistant,
    have_valve_regulation: bool,
    has_sync_entities: bool,
    safety_default_percent: float,
    expected_changed: bool,
    expected_hvac_mode: VThermHvacMode,
    expected_off_reason: str | None,
) -> None:
    """Keep synchronized and valve-regulated over_climate active in safety mode when default power is positive."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).is_over_climate = PropertyMock(return_value=True)
    type(fake_vtherm).have_valve_regulation = PropertyMock(return_value=have_valve_regulation)
    type(fake_vtherm).has_sync_entities = PropertyMock(return_value=has_sync_entities)
    type(fake_vtherm).is_active_in_safety_mode = PropertyMock(return_value=have_valve_regulation or has_sync_entities)
    type(fake_vtherm).vtherm_hvac_modes = PropertyMock(return_value=[VThermHvacMode_HEAT, VThermHvacMode_OFF])
    type(fake_vtherm).vtherm_preset_modes = PropertyMock(return_value=[VThermPreset.ECO, VThermPreset.COMFORT])
    type(fake_vtherm).is_sleeping = PropertyMock(return_value=False)
    type(fake_vtherm).hvac_off_reason = PropertyMock(return_value=None)
    type(fake_vtherm).is_inhibited = PropertyMock(return_value=False)
    type(fake_vtherm).last_central_mode = PropertyMock(return_value=CENTRAL_MODE_AUTO)
    fake_vtherm.set_hvac_off_reason = MagicMock()
    fake_vtherm.set_hvac_mode_reason = MagicMock()

    fake_vtherm.safety_manager = MagicMock()
    type(fake_vtherm.safety_manager).is_safety_detected = PropertyMock(return_value=True)
    type(fake_vtherm.safety_manager).safety_default_on_percent = PropertyMock(return_value=safety_default_percent)

    fake_vtherm.window_manager = MagicMock()
    type(fake_vtherm.window_manager).is_window_detected = PropertyMock(return_value=False)
    fake_vtherm.auto_start_stop_manager = MagicMock()
    type(fake_vtherm.auto_start_stop_manager).is_auto_stop_detected = PropertyMock(return_value=False)

    state_manager = StateManager()
    state_manager.requested_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=VThermPreset.COMFORT, target_temperature=19)
    state_manager.current_state.set_state(hvac_mode=VThermHvacMode_HEAT, preset=VThermPreset.COMFORT, target_temperature=19)
    state_manager.requested_state.reset_changed()
    state_manager.current_state.reset_changed()

    changed = await state_manager.calculate_current_hvac_mode(fake_vtherm)
    assert changed is expected_changed
    assert state_manager.current_state.hvac_mode == expected_hvac_mode
    if expected_off_reason is not None:
        fake_vtherm.set_hvac_off_reason.assert_called_with(expected_off_reason)
    else:
        fake_vtherm.set_hvac_off_reason.assert_not_called()


async def test_state_manager_safety_preserves_manual_target_temperature(hass: HomeAssistant) -> None:
    """When requested preset is NONE, safety mode preserves the manual target temperature instead of min_temp."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).ac_mode = PropertyMock(return_value=False)
    type(fake_vtherm).min_temp = PropertyMock(return_value=7.0)
    type(fake_vtherm).max_temp = PropertyMock(return_value=35.0)
    fake_vtherm.find_preset_temp = MagicMock(return_value=7.0)

    state_manager = StateManager()
    state_manager.requested_state.set_state(
        hvac_mode=VThermHvacMode_HEAT,
        preset=VThermPreset.NONE,
        target_temperature=21.0,
    )
    state_manager.current_state.set_state(
        hvac_mode=VThermHvacMode_HEAT,
        preset=VThermPreset.SAFETY,
        target_temperature=21.0,
    )

    state_manager.update_current_temp_from_requested(fake_vtherm)

    assert state_manager.current_state.target_temperature == 21.0
    fake_vtherm.find_preset_temp.assert_not_called()
