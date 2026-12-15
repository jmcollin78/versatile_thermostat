"""Test YAML and request-specific LLM exposure through Home Assistant."""

import pytest
import voluptuous as vol

from homeassistant.components.climate import SERVICE_SET_TEMPERATURE
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat import CONFIG_SCHEMA
from custom_components.versatile_thermostat.const import DOMAIN
from custom_components.versatile_thermostat.thermostat_switch import ThermostatOverSwitch

from .commons import FULL_SWITCH_CONFIG, create_thermostat

TOOL_SUFFIXES = {
    "list_vtherms",
    "get_status",
    "diagnose",
    "get_history",
    "get_logs",
    "get_plugins",
    "set_temperature",
    "set_preset",
    "set_hvac_mode",
    "check_tpi_optimization",
    "analyze_tpi_coefficients",
    "set_tpi_coefficients",
}
PROMPT_MARKER = "Versatile Thermostat tools understand requests in English or French."


@pytest.mark.parametrize(
    ("mode_config", "expected_mode"),
    [
        ({}, "all"),
        ({"llm_mode": "all"}, "all"),
        ({"llm_mode": "mcp_only"}, "mcp_only"),
        ({"llm_mode": "disabled"}, "disabled"),
    ],
)
def test_llm_mode_yaml(mode_config: dict[str, str], expected_mode: str) -> None:
    """Validate the mode and preserve other entries in the global schema."""
    settings = CONFIG_SCHEMA({DOMAIN: {"max_on_percent": "0.75", "safety_mode": {"check_outdoor_sensor": False}, **mode_config}})[DOMAIN]
    assert settings["llm_mode"] == expected_mode
    assert settings["max_on_percent"] == 0.75
    assert settings["safety_mode"] == {"check_outdoor_sensor": False}


@pytest.mark.parametrize("value", ["unknown", "MCP_ONLY", "", None, True, 1, 1.5, ["all"], {"all": True}])
def test_llm_mode_invalid_yaml(value: object) -> None:
    """Reject unsupported values and non-string YAML types."""
    with pytest.raises(vol.Invalid, match=r"llm_mode"):
        CONFIG_SCHEMA({DOMAIN: {"llm_mode": value}})


@pytest.fixture
async def llm_hass(hass: HomeAssistant, enable_custom_integrations) -> HomeAssistant:
    """Set up the real Assist API and the native climate intent provider."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "intent", {})
    assert await async_setup_component(hass, "llm", {})
    return hass


def _entry(name: str) -> MockConfigEntry:
    """Build a switch VTherm config entry using the startup fixture data."""
    return MockConfigEntry(domain=DOMAIN, title=name, unique_id=name, data={**FULL_SWITCH_CONFIG, CONF_NAME: name})


async def _assist_api(hass: HomeAssistant, platform: str) -> llm.APIInstance:
    """Build the same Assist API consumed by conversation agents and MCP."""
    context = llm.LLMContext(platform=platform, context=None, language="en", assistant="conversation", device_id=None)
    return await llm.async_get_api(hass, llm.LLM_API_ASSIST, context)


def _vtherm_tools(api: llm.APIInstance) -> set[str]:
    """Get the VTherm contribution without depending on other tool providers."""
    return {tool.name for tool in api.tools if tool.integration == DOMAIN}


@pytest.mark.parametrize(
    ("config", "platform", "allowed"),
    [
        pytest.param({}, "conversation", True, id="absent-section"),
        pytest.param({DOMAIN: {}}, "mcp_server", True, id="absent-option"),
        pytest.param({DOMAIN: {"llm_mode": "all"}}, "conversation", True, id="all-conversation"),
        pytest.param({DOMAIN: {"llm_mode": "all"}}, "mcp_server", True, id="all-mcp"),
        pytest.param({DOMAIN: {"llm_mode": "mcp_only"}}, "mcp_server", True, id="mcp-only-mcp"),
        pytest.param({DOMAIN: {"llm_mode": "mcp_only"}}, "conversation", False, id="mcp-only-conversation"),
        pytest.param({DOMAIN: {"llm_mode": "mcp_only"}}, "openai_conversation", False, id="mcp-only-openai"),
        pytest.param({DOMAIN: {"llm_mode": "disabled"}}, "mcp_server", False, id="disabled-mcp"),
        pytest.param({DOMAIN: {"llm_mode": "disabled"}}, "conversation", False, id="disabled-conversation"),
    ],
)
async def test_llm_exposure(llm_hass: HomeAssistant, fake_underlying_switch, config: dict, platform: str, allowed: bool) -> None:
    """Assemble VTherm's historical tools and prompt only for allowed contexts."""
    assert await async_setup_component(llm_hass, DOMAIN, config)
    thermostat = await create_thermostat(llm_hass, _entry("vt_test"), "climate.vt_test")
    assert isinstance(thermostat, ThermostatOverSwitch)
    async_expose_entity(llm_hass, "conversation", thermostat.entity_id, True)
    await llm_hass.async_block_till_done()

    api = await _assist_api(llm_hass, platform)
    expected_tools = {f"{DOMAIN}__{suffix}" for suffix in TOOL_SUFFIXES} if allowed else set()
    assert _vtherm_tools(api) == expected_tools
    assert (PROMPT_MARKER in api.api_prompt) is allowed
    assert "climate__HassClimateSetTemperature" in {tool.name for tool in api.tools}


async def test_mcp_only_preserves_entity_exposure(llm_hass: HomeAssistant, fake_underlying_switch) -> None:
    """List only VTherms exposed to Assist even when the MCP context is allowed."""
    assert await async_setup_component(llm_hass, DOMAIN, {DOMAIN: {"llm_mode": "mcp_only"}})
    visible = await create_thermostat(llm_hass, _entry("vt_visible"), "climate.vt_visible")
    hidden = await create_thermostat(llm_hass, _entry("vt_hidden"), "climate.vt_hidden")
    async_expose_entity(llm_hass, "conversation", visible.entity_id, True)
    async_expose_entity(llm_hass, "conversation", hidden.entity_id, False)
    await llm_hass.async_block_till_done()

    api = await _assist_api(llm_hass, "mcp_server")
    tool = next(tool for tool in api.tools if tool.name == f"{DOMAIN}__list_vtherms")
    result = await tool.async_call(llm_hass, llm.ToolInput(tool_name=tool.name, tool_args={}), api.llm_context)
    assert [item["entity_id"] for item in result.data["thermostats"]] == [visible.entity_id]

    async_expose_entity(llm_hass, "conversation", visible.entity_id, False)
    api = await _assist_api(llm_hass, "mcp_server")
    assert not _vtherm_tools(api)
    assert PROMPT_MARKER not in api.api_prompt


async def test_disabled_survives_last_entry_reload(llm_hass: HomeAssistant, fake_underlying_switch) -> None:
    """Keep the mode after the last entry reload and allow native climate services."""
    assert await async_setup_component(llm_hass, DOMAIN, {DOMAIN: {"llm_mode": "disabled"}})
    entry = _entry("vt_test")
    thermostat = await create_thermostat(llm_hass, entry, "climate.vt_test")
    async_expose_entity(llm_hass, "conversation", thermostat.entity_id, True)
    assert await llm_hass.config_entries.async_reload(entry.entry_id)
    await llm_hass.async_block_till_done()

    api = await _assist_api(llm_hass, "mcp_server")
    assert "climate__HassClimateSetTemperature" in {tool.name for tool in api.tools}
    assert not _vtherm_tools(api)
    assert PROMPT_MARKER not in api.api_prompt

    await llm_hass.services.async_call(
        "climate",
        SERVICE_SET_TEMPERATURE,
        {ATTR_ENTITY_ID: thermostat.entity_id, ATTR_TEMPERATURE: 19},
        blocking=True,
    )
    state = llm_hass.states.get(thermostat.entity_id)
    assert state is not None
    assert state.attributes[ATTR_TEMPERATURE] == 19
