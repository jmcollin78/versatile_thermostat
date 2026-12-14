"""Exposure policy for VTherm's contribution to the Home Assistant LLM API."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.llm import LLM_API_ASSIST, LLMContext

from ..const import DATA_LLM_MODE, DEFAULT_LLM_MODE, LLM_MODE_ALL, LLM_MODE_MCP_ONLY


def should_expose_tools(hass: HomeAssistant, llm_context: LLMContext, api_id: str) -> bool:
    """Return whether the configured mode allows VTherm tools for this request."""
    if api_id != LLM_API_ASSIST:
        return False

    mode = hass.data.get(DATA_LLM_MODE, DEFAULT_LLM_MODE)
    return mode == LLM_MODE_ALL or (mode == LLM_MODE_MCP_ONLY and llm_context.platform == "mcp_server")
