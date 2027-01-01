# pylint: disable=unused-argument, wildcard-import, unused-wildcard-import
"""Climate requests made while window turn-off is active."""

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.climate import ATTR_HVAC_MODE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE

from .commons import *
from .test_config_flow import _start_over_switch_flow


WINDOW_BLOCK_START = "window_block_start_requests"


@pytest.fixture
async def make_window_climate(hass, fake_underlying_climate_off_cool, skip_hass_states_is_state):
    """Create a climate with independently configured window settings."""
    entities = []

    async def make_climate(*, enabled=True, action=CONF_WINDOW_TURN_OFF, central=False, automatic=False):
        config = {
            **PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
            CONF_USE_WINDOW_FEATURE: True,
            CONF_USE_WINDOW_CENTRAL_CONFIG: central,
            CONF_WINDOW_SENSOR: "binary_sensor.mock_window_sensor",
            CONF_WINDOW_DELAY: 30,
            CONF_WINDOW_OFF_DELAY: 120,
            CONF_WINDOW_ACTION: action,
            CONF_AC_MODE: True,
        }
        if enabled is not None:
            config[WINDOW_BLOCK_START] = enabled
        if automatic:
            config.pop(CONF_WINDOW_SENSOR)
            config.update(
                {
                    CONF_WINDOW_AUTO_OPEN_THRESHOLD: 3,
                    CONF_WINDOW_AUTO_CLOSE_THRESHOLD: 1,
                    CONF_WINDOW_AUTO_MAX_DURATION: 30,
                }
            )
        entry = MockConfigEntry(domain=DOMAIN, title="Window Climate", unique_id="window_climate", data=config)
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
        entities.append(entity)
        await entity.async_set_hvac_mode(VThermHvacMode_OFF)
        return entity

    yield make_climate
    for entity in entities:
        entity.remove_thermostat()


async def change_window(entity, opened):
    """Apply a completed window timer, or return it for a delayed close."""
    with patch("homeassistant.helpers.condition.state", return_value=True):
        callback = await send_window_change_event(entity, opened, not opened, datetime.now(), sleep=False)
        await callback(None)
    await entity.hass.async_block_till_done()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("service", ["set_hvac_mode", "turn_on", "set_temperature"])
async def test_window_blocks_a_new_direct_start(hass, make_window_climate, service):
    """A start request cannot survive a window block and start on closing."""
    entity = await make_window_climate()
    await entity.async_set_temperature(temperature=24)
    await change_window(entity, True)
    assert entity.window_manager.is_window_detected
    assert entity.requested_state.hvac_mode == VThermHvacMode_OFF

    data = {ATTR_ENTITY_ID: entity.entity_id}
    if service == "set_hvac_mode":
        data[ATTR_HVAC_MODE] = HVACMode.COOL
    elif service == "set_temperature":
        data.update({ATTR_HVAC_MODE: HVACMode.COOL, ATTR_TEMPERATURE: 20})

    underlying = entity.underlying_entity(0)
    with patch.object(underlying, "hass_services_async_call", new_callable=AsyncMock) as send:
        await hass.services.async_call(CLIMATE_DOMAIN, service, data, blocking=True)
        await hass.async_block_till_done()
        assert entity.requested_state.hvac_mode == VThermHvacMode_OFF
        assert entity.requested_state.target_temperature == 24
        send.assert_not_called()

        await change_window(entity, False)
        assert entity.requested_state.hvac_mode == VThermHvacMode_OFF
        assert entity.vtherm_hvac_mode == VThermHvacMode_OFF
        send.assert_not_called()


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_start_is_blocked_during_window_closing_delay(hass, make_window_climate):
    """Closing the contact does not lift protection until its timer expires."""
    entity = await make_window_climate()
    await change_window(entity, True)
    with patch("homeassistant.helpers.condition.state", return_value=True):
        close = await send_window_change_event(entity, False, True, datetime.now(), sleep=False)
        assert entity.window_manager.is_window_detected
        await entity.async_set_hvac_mode(VThermHvacMode_COOL)
        assert entity.requested_state.hvac_mode == VThermHvacMode_OFF
        await close(None)
    assert entity.vtherm_hvac_mode == VThermHvacMode_OFF


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("enabled", [False, None])
async def test_window_start_default_preserves_request(hass, make_window_climate, enabled):
    """Entries without the option keep the existing deferred-start behavior."""
    entity = await make_window_climate(enabled=enabled)
    await change_window(entity, True)
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    assert entity.requested_state.hvac_mode == VThermHvacMode_COOL
    assert entity.vtherm_hvac_mode == VThermHvacMode_OFF
    await change_window(entity, False)
    assert entity.vtherm_hvac_mode == VThermHvacMode_COOL


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_active_request_restores_or_can_be_cancelled(hass, make_window_climate):
    """An active request resumes unless an explicit off cancels it."""
    entity = await make_window_climate()
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    await change_window(entity, True)
    assert entity.requested_state.hvac_mode == VThermHvacMode_COOL
    assert entity.vtherm_hvac_mode == VThermHvacMode_OFF
    await change_window(entity, False)
    assert entity.vtherm_hvac_mode == VThermHvacMode_COOL

    await change_window(entity, True)
    await entity.async_set_hvac_mode(VThermHvacMode_OFF)
    assert entity.requested_state.hvac_mode == VThermHvacMode_OFF
    await change_window(entity, False)
    assert entity.vtherm_hvac_mode == VThermHvacMode_OFF


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_temperature_only_is_accepted_during_window_block(hass, make_window_climate):
    """Changing just the setpoint never starts the thermostat."""
    entity = await make_window_climate()
    await change_window(entity, True)
    await entity.async_set_temperature(temperature=21)
    assert entity.requested_state.target_temperature == 21
    assert entity.requested_state.hvac_mode == VThermHvacMode_OFF


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("bypass,action", [(True, CONF_WINDOW_TURN_OFF), (False, CONF_WINDOW_ECO_TEMP)])
async def test_start_allowed_without_turn_off_protection(hass, make_window_climate, bypass, action):
    """The start gate follows the effective action and the bypass."""
    entity = await make_window_climate(action=action)
    await change_window(entity, True)
    if bypass:
        await entity.service_set_window_bypass_state(True)
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    assert entity.requested_state.hvac_mode == VThermHvacMode_COOL


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_start_is_allowed_before_the_opening_delay(hass, make_window_climate):
    """The physical contact alone does not activate the configured policy."""
    entity = await make_window_climate()
    with patch("homeassistant.helpers.condition.state", return_value=True):
        opening = await send_window_change_event(entity, True, False, datetime.now(), sleep=False)
        assert not entity.window_manager.is_window_detected
        await entity.async_set_hvac_mode(VThermHvacMode_COOL)
        assert entity.requested_state.hvac_mode == VThermHvacMode_COOL
        await opening(None)
    assert entity.vtherm_hvac_mode == VThermHvacMode_OFF
    await change_window(entity, False)
    assert entity.vtherm_hvac_mode == VThermHvacMode_COOL


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_automatic_window_detection_blocks_a_new_start(hass, make_window_climate):
    """An automatic open-window alert uses the same start policy."""
    entity = await make_window_climate(automatic=True)
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    algorithm = entity.window_manager._window_auto_algo
    with patch.object(algorithm, "add_temp_measurement", return_value=-4), patch.object(
        algorithm, "is_window_open_detected", return_value=True
    ):
        await entity.window_manager.manage_window_auto()
    assert entity.window_manager.is_window_detected
    await entity.async_set_hvac_mode(VThermHvacMode_OFF)
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    assert entity.requested_state.hvac_mode == VThermHvacMode_OFF
    assert entity.vtherm_hvac_mode == VThermHvacMode_OFF


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
@pytest.mark.parametrize("use_central", [True, False])
async def test_window_start_setting_respects_central_inheritance(
    hass, init_vtherm_api, make_window_climate, use_central
):
    """A thermostat can inherit the central policy or choose its own setting."""
    await create_central_config(
        hass,
        FULL_CENTRAL_CONFIG
        | {WINDOW_BLOCK_START: True, CONF_WINDOW_ACTION: CONF_WINDOW_TURN_OFF},
    )
    entity = await make_window_climate(enabled=False, central=use_central)
    await change_window(entity, True)
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    expected = VThermHvacMode_OFF if use_central else VThermHvacMode_COOL
    assert entity.requested_state.hvac_mode == expected
    await change_window(entity, False)
    assert entity.vtherm_hvac_mode == expected


async def test_window_start_setting_is_persisted_by_config_flow(
    hass, skip_hass_states_get, init_central_config
):
    """The local window form saves the optional start protection."""
    result = await _start_over_switch_flow(hass)
    flow_id = result["flow_id"]
    result = await hass.config_entries.flow.async_configure(flow_id, user_input={"next_step_id": "features"})
    result = await hass.config_entries.flow.async_configure(
        flow_id,
        user_input={
            CONF_USE_WINDOW_FEATURE: True,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
        },
    )
    result = await hass.config_entries.flow.async_configure(flow_id, user_input={"next_step_id": "window"})
    result = await hass.config_entries.flow.async_configure(
        flow_id,
        user_input={CONF_WINDOW_SENSOR: "binary_sensor.window_sensor", CONF_USE_WINDOW_CENTRAL_CONFIG: False},
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "window"
    window_values = {CONF_WINDOW_DELAY: 30, CONF_WINDOW_OFF_DELAY: 120, CONF_WINDOW_ACTION: CONF_WINDOW_TURN_OFF}
    assert result["data_schema"](window_values)[WINDOW_BLOCK_START] is False
    result = await hass.config_entries.flow.async_configure(
        flow_id, user_input={**window_values, WINDOW_BLOCK_START: True}
    )
    for _ in range(4):
        if result["type"] != FlowResultType.FORM:
            break
        result = await hass.config_entries.flow.async_configure(flow_id, user_input={})
    assert result["type"] == FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(flow_id, user_input={"next_step_id": "finalize"})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][WINDOW_BLOCK_START] is True
