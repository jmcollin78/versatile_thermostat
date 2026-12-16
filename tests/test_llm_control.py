"""Tests for Versatile Thermostat Assist LLM write tools (temperature, preset, HVAC mode)."""

from unittest.mock import patch

import pytest
from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_READ_ONLY, GROUP_ID_USER
from homeassistant.components.climate import HVACMode
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.const import CONF_NAME, EVENT_CALL_SERVICE
from homeassistant.core import Context, HomeAssistant, ServiceRegistry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import llm as ha_llm
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

if not all(hasattr(ha_llm, name) for name in ("ToolAnnotations", "ToolResult")):
    pytest.skip(
        "Home Assistant LLM ToolAnnotations/ToolResult API is unavailable in this test environment",
        allow_module_level=True,
    )

from custom_components.versatile_thermostat.const import DOMAIN, VThermPreset
from custom_components.versatile_thermostat.thermostat_switch import ThermostatOverSwitch

from .commons import FULL_SWITCH_CONFIG, create_thermostat


@pytest.fixture(name="llm_control")
async def llm_control_setup(  # pylint: disable=unused-argument
    hass: HomeAssistant, enable_custom_integrations, fake_underlying_switch
):
    """Set up HA Assist LLM with an exposed switch VTherm and real HA users."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "intent", {})
    assert await async_setup_component(hass, "llm", {})
    assert await async_setup_component(hass, DOMAIN, {})

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="vt_control",
        unique_id="vt_control",
        data={**FULL_SWITCH_CONFIG, CONF_NAME: "vt_control"},
    )
    thermostat = await create_thermostat(hass, entry, "climate.vt_control")
    assert isinstance(thermostat, ThermostatOverSwitch)
    async_expose_entity(hass, "conversation", thermostat.entity_id, True)
    await hass.async_block_till_done()

    admin_user = await hass.auth.async_create_user("Admin User", group_ids=[GROUP_ID_ADMIN])
    control_user = await hass.auth.async_create_user("Control User", group_ids=[GROUP_ID_USER])
    readonly_user = await hass.auth.async_create_user("Read Only User", group_ids=[GROUP_ID_READ_ONLY])

    return hass, thermostat, admin_user, control_user, readonly_user


async def _get_tool(hass: HomeAssistant, tool_suffix: str, user_id: str | None) -> tuple[ha_llm.Tool, ha_llm.LLMContext]:
    """Fetch a registered VTherm tool from Assist API with the requested user context."""
    context = Context(user_id=user_id) if user_id is not None else None
    llm_ctx = ha_llm.LLMContext(
        platform="conversation",
        context=context,
        language="en",
        assistant="conversation",
        device_id=None,
    )
    api = await ha_llm.async_get_api(hass, ha_llm.LLM_API_ASSIST, llm_ctx)
    tool = next(t for t in api.tools if t.name == f"{DOMAIN}__{tool_suffix}")
    return tool, api.llm_context


@pytest.mark.parametrize("user_kind", ["admin", "non_admin_control"])
async def test_llm_write_tools_authorized_execution(llm_control, user_kind: str) -> None:
    """Authorized admin and non-admin control users can set HVAC mode, preset, and target temperature."""
    hass, thermostat, admin_user, control_user, _ = llm_control
    user = admin_user if user_kind == "admin" else control_user
    assert user.is_admin is (user_kind == "admin")
    entity_id = thermostat.entity_id

    # 1. Set HVAC mode
    hvac_tool, llm_ctx = await _get_tool(hass, "set_hvac_mode", user.id)
    hvac_res = await hvac_tool.async_call(
        hass,
        ha_llm.ToolInput(tool_name=hvac_tool.name, tool_args={"entity_id": entity_id, "hvac_mode": HVACMode.HEAT}),
        llm_ctx,
    )
    assert hvac_res.error is False
    assert hvac_res.data["success"] is True
    assert hvac_res.data["action"] == "set_hvac_mode"
    assert hvac_res.data["requested"] == {"entity_id": entity_id, "hvac_mode": HVACMode.HEAT}
    assert hass.states.get(entity_id).state == HVACMode.HEAT

    # 2. Set preset
    preset_tool, llm_ctx = await _get_tool(hass, "set_preset", user.id)
    preset_res = await preset_tool.async_call(
        hass,
        ha_llm.ToolInput(tool_name=preset_tool.name, tool_args={"entity_id": entity_id, "preset": VThermPreset.COMFORT}),
        llm_ctx,
    )
    assert preset_res.error is False
    assert preset_res.data["success"] is True
    assert preset_res.data["action"] == "set_preset"
    assert hass.states.get(entity_id).attributes["preset_mode"] == VThermPreset.COMFORT

    # 3. Set temperature
    temp_tool, llm_ctx = await _get_tool(hass, "set_temperature", user.id)
    temp_res = await temp_tool.async_call(
        hass,
        ha_llm.ToolInput(tool_name=temp_tool.name, tool_args={"entity_id": entity_id, "temperature": 20.5}),
        llm_ctx,
    )
    assert temp_res.error is False
    assert temp_res.data["success"] is True
    assert temp_res.data["action"] == "set_temperature"
    assert hass.states.get(entity_id).attributes["temperature"] == 20.5


@pytest.mark.parametrize(
    ("tool_suffix", "extra_args"),
    [
        ("set_temperature", {"temperature": 20.0}),
        ("set_preset", {"preset": VThermPreset.COMFORT}),
        ("set_hvac_mode", {"hvac_mode": HVACMode.HEAT}),
    ],
)
@pytest.mark.parametrize("reason", ["unauthenticated", "unknown_user", "no_control_permission"])
async def test_llm_write_tools_permission_refusals(
    llm_control, tool_suffix: str, extra_args: dict, reason: str
) -> None:
    """Write tools refuse unauthenticated, unknown, and read-only users without calling any service."""
    hass, thermostat, _, _, readonly_user = llm_control
    entity_id = thermostat.entity_id

    if reason == "unauthenticated":
        user_id = None
    elif reason == "unknown_user":
        user_id = "nonexistent-user-id"
    else:
        user_id = readonly_user.id

    tool, llm_ctx = await _get_tool(hass, tool_suffix, user_id)

    calls = []
    unsub = hass.bus.async_listen(EVENT_CALL_SERVICE, calls.append)
    try:
        result = await tool.async_call(
            hass,
            ha_llm.ToolInput(tool_name=tool.name, tool_args={"entity_id": entity_id, **extra_args}),
            llm_ctx,
        )
        await hass.async_block_till_done()
    finally:
        unsub()

    assert result.error is True
    assert "error" in result.data
    assert calls == []


@pytest.mark.parametrize(
    ("tool_suffix", "bad_args", "expected_msg"),
    [
        ("set_temperature", {"temperature": 5.0}, "below the VTherm minimum"),
        ("set_temperature", {"temperature": 45.0}, "above the VTherm maximum"),
        ("set_preset", {"preset": "nonexistent_preset"}, "Preset is not available"),
        ("set_hvac_mode", {"hvac_mode": HVACMode.COOL}, "HVAC mode is not available"),
    ],
)
async def test_llm_write_tools_unsupported_values_refused(
    llm_control, tool_suffix: str, bad_args: dict, expected_msg: str
) -> None:
    """Write tools reject out-of-range temperatures and unsupported presets/modes without calling services."""
    hass, thermostat, admin_user, _, _ = llm_control
    entity_id = thermostat.entity_id
    tool, llm_ctx = await _get_tool(hass, tool_suffix, admin_user.id)

    calls = []
    unsub = hass.bus.async_listen(EVENT_CALL_SERVICE, calls.append)
    try:
        result = await tool.async_call(
            hass,
            ha_llm.ToolInput(tool_name=tool.name, tool_args={"entity_id": entity_id, **bad_args}),
            llm_ctx,
        )
        await hass.async_block_till_done()
    finally:
        unsub()

    assert result.error is True
    assert expected_msg in result.data["error"]
    assert calls == []


@pytest.mark.parametrize(
    ("tool_suffix", "args"),
    [
        ("set_temperature", {"temperature": 20.0}),
        ("set_preset", {"preset": VThermPreset.COMFORT}),
        ("set_hvac_mode", {"hvac_mode": HVACMode.HEAT}),
    ],
)
async def test_llm_write_tools_missing_state_and_service_error(
    llm_control, tool_suffix: str, args: dict
) -> None:
    """Write tools return structured errors when the entity state is missing or the service call fails."""
    hass, thermostat, admin_user, _, _ = llm_control
    entity_id = thermostat.entity_id
    tool, llm_ctx = await _get_tool(hass, tool_suffix, admin_user.id)

    # 1. Service error propagates as structured ToolResult error
    with patch.object(ServiceRegistry, "async_call", side_effect=HomeAssistantError("boom")):
        err_res = await tool.async_call(
            hass,
            ha_llm.ToolInput(tool_name=tool.name, tool_args={"entity_id": entity_id, **args}),
            llm_ctx,
        )
    assert err_res.error is True
    assert "boom" in err_res.data["error"]

    # 2. Missing state returns not-found error without calling any service
    hass.states.async_remove(entity_id)
    calls = []
    unsub = hass.bus.async_listen(EVENT_CALL_SERVICE, calls.append)
    try:
        missing_res = await tool.async_call(
            hass,
            ha_llm.ToolInput(tool_name=tool.name, tool_args={"entity_id": entity_id, **args}),
            llm_ctx,
        )
        await hass.async_block_till_done()
    finally:
        unsub()
    assert missing_res.error is True
    assert "not found" in missing_res.data["error"]
    assert calls == []
