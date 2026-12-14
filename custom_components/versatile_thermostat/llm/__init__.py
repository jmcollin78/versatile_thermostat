"""LLM/MCP tools for Versatile Thermostat.

Level 1:
- list VTherms
- get complete state
- diagnose a VTherm

Level 2A:
- set target temperature
- set preset mode
- set HVAC mode

The tools are exposed through Home Assistant's LLM API and can therefore be
published by Home Assistant's official MCP Server.

Read tools are marked read-only. Write tools are intentionally limited to the
standard Home Assistant climate services or the VTherm TPI service, targeting
only VTherm entities exposed to Assist.

Targeted at the Home Assistant LLM API available in October 2026.
"""

import asyncio
import math
import secrets
import time
from collections.abc import Mapping
from datetime import date, datetime
from enum import Enum
from typing import Any

import probatio

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ATTR_PRESET_MODE,
    DOMAIN as CLIMATE_DOMAIN,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_PRESET_MODE,
    SERVICE_SET_TEMPERATURE,
)
from homeassistant.components.homeassistant import async_should_expose
from homeassistant.components.llm import LLMTools
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_TEMPERATURE,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm

from ..const import DOMAIN, SERVICE_SET_TPI_PARAMETERS
from .diagnostics import GetVThermLogsTool, GetVThermPluginsTool, _target
from .exposure import should_expose_tools
from .central_configuration import CentralConfigurationSnapshot
from ..recorder_export import async_export_history
from ..tpi_history import TPIHistory
from ..tpi_identification import IdentificationError, TPIIdentification

READ_ONLY_ANNOTATIONS = llm.ToolAnnotations(
    read_only=True,
    destructive=False,
    idempotent=True,
    open_world=False,
)

WRITE_ANNOTATIONS = llm.ToolAnnotations(
    read_only=False,
    destructive=False,
    idempotent=True,
    open_world=False,
)

# Public VTherm documentation.
DOCS_FR = "https://www.versatile-thermostat.org/fr/"
DOCS_EN = "https://www.versatile-thermostat.org/en/"
REFERENCE_FR = "https://www.versatile-thermostat.org/fr/docs/reference/"
REFERENCE_EN = "https://www.versatile-thermostat.org/en/docs/reference/"
LOG_COLLECTOR_FR = (
    "https://www.versatile-thermostat.org/fr/docs/feature-logs-collector/"
)
LOG_COLLECTOR_EN = (
    "https://www.versatile-thermostat.org/en/docs/feature-logs-collector/"
)
LOG_ANALYZER = "https://www.versatile-thermostat.org/fr/debugger/"
OFFICIAL_REPOSITORY = "https://github.com/jmcollin78/versatile_thermostat"

# VTherm sections documented in the entity state attributes.
# Returning complete sections avoids duplicating the thermostat's internal
# decision logic in the LLM layer.
DIAGNOSTIC_SECTIONS = (
    "configuration",
    "current_state",
    "requested_state",
    "specific_states",
    "preset_temperatures",
    "presence_manager",
    "motion_manager",
    "power_manager",
    "window_manager",
    "safety_manager",
    "auto_start_stop_manager",
    "lock_manager",
    "heating_failure_detection",
    "vtherm_over_switch",
    "vtherm_over_climate",
    "vtherm_over_valve",
)


def _is_french(language: str | None) -> bool:
    """Return True when the request language is French."""
    return bool(language and language.lower().startswith("fr"))


def _support_resources(language: str | None) -> dict[str, Any]:
    """Return VTherm support resources in both French and English."""
    preferred_language = "fr" if _is_french(language) else "en"
    preferred_documentation = DOCS_FR if preferred_language == "fr" else DOCS_EN
    preferred_reference = REFERENCE_FR if preferred_language == "fr" else REFERENCE_EN
    preferred_log_collector = (
        LOG_COLLECTOR_FR if preferred_language == "fr" else LOG_COLLECTOR_EN
    )

    return {
        "preferred_language": preferred_language,
        "documentation": preferred_documentation,
        "reference": preferred_reference,
        "log_collector": preferred_log_collector,
        "documentation_fr": DOCS_FR,
        "documentation_en": DOCS_EN,
        "reference_fr": REFERENCE_FR,
        "reference_en": REFERENCE_EN,
        "log_collector_fr": LOG_COLLECTOR_FR,
        "log_collector_en": LOG_COLLECTOR_EN,
        "log_analyzer": LOG_ANALYZER,
        "official_repository": OFFICIAL_REPOSITORY,
        "log_download_action": "versatile_thermostat.download_logs",
        "guidance_fr": (
            "Pour un diagnostic complexe, consulter le site de documentation VTherm "
            "correspondant à la fonction concernée. Si l'état courant ne suffit "
            "pas, proposer l'export des logs avec versatile_thermostat.download_logs "
            "puis leur analyse avec l'analyseur de logs."
        ),
        "guidance_en": (
            "For complex troubleshooting, consult the VTherm documentation website "
            "for the feature involved. If the current state is not enough, suggest "
            "exporting logs with versatile_thermostat.download_logs and analyzing "
            "them with the log analyzer."
        ),
    }


def _json_safe(value: Any) -> Any:
    """Return a JSON-serializable representation of a Home Assistant value."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Enum):
        return _json_safe(value.value)

    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}

    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item) for item in value]

    return str(value)


def _section(attributes: Mapping[str, Any], name: str) -> dict[str, Any]:
    """Return a nested VTherm state section, or an empty dict."""
    value = attributes.get(name)
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    return {}


def _first_value(attributes: Mapping[str, Any], *keys: str) -> Any:
    """Return the first non-None attribute value among keys."""
    for key in keys:
        if (value := attributes.get(key)) is not None:
            return value
    return None


def _target_minus_current(attributes: Mapping[str, Any]) -> float | None:
    """Return target minus current temperature when both are numeric."""
    current = attributes.get("current_temperature")
    target = attributes.get("temperature")

    if (
        isinstance(current, (int, float))
        and not isinstance(current, bool)
        and isinstance(target, (int, float))
        and not isinstance(target, bool)
    ):
        return round(float(target) - float(current), 3)

    return None


def _compact_state(state: State) -> dict[str, Any]:
    """Return a compact climate/VTherm state snapshot."""
    attributes = state.attributes
    specific_states = _section(attributes, "specific_states")
    configuration = _section(attributes, "configuration")

    return {
        "entity_id": state.entity_id,
        "name": _json_safe(attributes.get("friendly_name")),
        "hvac_mode": state.state,
        "hvac_action": _json_safe(attributes.get("hvac_action")),
        "preset_mode": _json_safe(attributes.get("preset_mode")),
        "current_temperature": _json_safe(attributes.get("current_temperature")),
        "target_temperature": _json_safe(attributes.get("temperature")),
        "target_minus_current": _target_minus_current(attributes),
        "min_temperature": _json_safe(
            _first_value(attributes, "min_temp", "temp_min")
        ),
        "max_temperature": _json_safe(
            _first_value(attributes, "max_temp", "temp_max")
        ),
        "target_temperature_step": _json_safe(attributes.get("target_temp_step")),
        "hvac_modes": _json_safe(attributes.get("hvac_modes", [])),
        "preset_modes": _json_safe(attributes.get("preset_modes", [])),
        "thermostat_type": _json_safe(
            _first_value(configuration, "thermostat_type", "type")
        ),
        "messages": _json_safe(specific_states.get("messages", [])),
    }


def _get_vtherm_entity_ids(
    hass: HomeAssistant,
    llm_context: llm.LLMContext,
) -> list[str]:
    """Return loaded VTherm climate entity IDs exposed to Assist."""
    entity_registry = er.async_get(hass)
    entity_ids: set[str] = set()

    for config_entry in hass.config_entries.async_entries(DOMAIN):
        for registry_entry in er.async_entries_for_config_entry(
            entity_registry,
            config_entry.entry_id,
        ):
            entity_id = registry_entry.entity_id

            if not entity_id.startswith(f"{CLIMATE_DOMAIN}."):
                continue

            if hass.states.get(entity_id) is None:
                continue

            if not async_should_expose(
                hass,
                llm_context.assistant,
                entity_id,
            ):
                continue

            entity_ids.add(entity_id)

    return sorted(entity_ids)


def _state_or_error(
    hass: HomeAssistant,
    entity_id: str,
) -> tuple[State | None, llm.ToolResult | None]:
    """Return a state or a standardized tool error."""
    state = hass.states.get(entity_id)

    if state is None:
        return None, llm.ToolResult(
            data={
                "error": "Versatile Thermostat entity not found or not loaded",
                "entity_id": entity_id,
            },
            error=True,
        )

    return state, None


async def _control_permission_error(
    hass: HomeAssistant,
    llm_context: llm.LLMContext,
    entity_id: str,
) -> llm.ToolResult | None:
    """Return an error if the authenticated user cannot control the entity.

    Write tools intentionally require an authenticated user context. This keeps
    tool calls attributable and lets Home Assistant permissions apply.
    """
    context = llm_context.context

    if context is None or context.user_id is None:
        return llm.ToolResult(
            data={
                "error": (
                    "An authenticated Home Assistant user context is required "
                    "for VTherm write tools."
                ),
                "entity_id": entity_id,
            },
            error=True,
        )

    user = await hass.auth.async_get_user(context.user_id)
    if user is None:
        return llm.ToolResult(
            data={
                "error": "Authenticated Home Assistant user was not found.",
                "entity_id": entity_id,
            },
            error=True,
        )

    if not user.is_admin and not user.permissions.check_entity(
        entity_id, POLICY_CONTROL
    ):
        return llm.ToolResult(
            data={
                "error": "User is not allowed to control this VTherm entity.",
                "entity_id": entity_id,
            },
            error=True,
        )

    return None


def _temperature_range(attributes: Mapping[str, Any]) -> tuple[float | None, float | None]:
    """Return the entity-specific target temperature range."""
    minimum = _first_value(attributes, "min_temp", "temp_min")
    maximum = _first_value(attributes, "max_temp", "temp_max")

    min_value = (
        float(minimum)
        if isinstance(minimum, (int, float)) and not isinstance(minimum, bool)
        else None
    )
    max_value = (
        float(maximum)
        if isinstance(maximum, (int, float)) and not isinstance(maximum, bool)
        else None
    )

    return min_value, max_value


def _write_result(
    *,
    action: str,
    requested: dict[str, Any],
    state: State | None,
) -> llm.ToolResult:
    """Return a consistent successful write result."""
    return llm.ToolResult(
        data={
            "success": True,
            "action": action,
            "requested": _json_safe(requested),
            "state_after_call": _compact_state(state) if state else None,
            "note": (
                "VTherm can subsequently adjust the effective state according to "
                "its configured rules (preset, central mode, window, power, safety, "
                "auto-start/stop, regulation, etc.)."
            ),
        }
    )


class ListVThermsTool(llm.Tool):
    """List Versatile Thermostat entities exposed to Assist."""

    name = f"{DOMAIN}__list_vtherms"
    title = "List VTherms / Lister les VTherm"
    description = (
        "EN: List Versatile Thermostat climate entities available to the assistant "
        "with a compact state summary and central configuration usage. "
        "FR: Liste les entités climate Versatile Thermostat disponibles pour "
        "l'assistant avec un résumé de leur état et leur utilisation de la "
        "configuration centrale. Read-only / lecture seule."
    )
    integration = DOMAIN
    annotations = READ_ONLY_ANNOTATIONS

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """List available VTherms."""
        entity_ids = _get_vtherm_entity_ids(hass, llm_context)
        central = await CentralConfigurationSnapshot.async_create(
            hass, llm_context, entity_ids
        )
        thermostats = [
            {
                **_compact_state(state),
                "central_configuration": (
                    central.thermostat(entity_id)
                    if central else CentralConfigurationSnapshot.unavailable()
                ),
            }
            for entity_id in entity_ids
            if (state := hass.states.get(entity_id)) is not None
        ]

        return llm.ToolResult(
            data={
                "central_configuration": (
                    central.as_dict()
                    if central else CentralConfigurationSnapshot.unavailable()
                ),
                "count": len(thermostats),
                "thermostats": thermostats,
            }
        )


class GetVThermStatusTool(llm.Tool):
    """Return the complete current Home Assistant state of one VTherm."""

    name = f"{DOMAIN}__get_status"
    title = "Get VTherm status / État VTherm"
    description = (
        "EN: Return the complete current Home Assistant state and all attributes "
        "of one Versatile Thermostat, including central configuration and inheritance. "
        "FR: Retourne l'état Home Assistant courant complet et tous les attributs "
        "d'un Versatile Thermostat, avec la configuration centrale et l'héritage. "
        "Read-only / lecture seule."
    )
    integration = DOMAIN
    annotations = READ_ONLY_ANNOTATIONS

    def __init__(self, entity_ids: list[str]) -> None:
        """Initialize the tool."""
        self.parameters = probatio.Schema(
            {
                probatio.Required(
                    "entity_id",
                    description=(
                        "VTherm climate entity ID / entity_id climate du VTherm"
                    ),
                ): probatio.In(entity_ids),
            }
        )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """Return the full state of one VTherm."""
        data = self.parameters(tool_input.tool_args)
        entity_id = data["entity_id"]

        state, error = _state_or_error(hass, entity_id)
        if error is not None:
            return error

        assert state is not None
        central = await CentralConfigurationSnapshot.async_create(
            hass, llm_context, [entity_id]
        )

        return llm.ToolResult(
            data={
                "central_configuration": (
                    central.as_dict(entity_id)
                    if central else CentralConfigurationSnapshot.unavailable()
                ),
                "entity_id": entity_id,
                "state": state.state,
                "last_changed": state.last_changed.isoformat(),
                "last_updated": state.last_updated.isoformat(),
                "attributes": _json_safe(dict(state.attributes)),
            }
        )


class DiagnoseVThermTool(llm.Tool):
    """Return structured VTherm diagnostic information."""

    name = f"{DOMAIN}__diagnose"
    title = "Diagnose VTherm / Diagnostiquer VTherm"
    description = (
        "EN: Debug, diagnose or troubleshoot a Versatile Thermostat. Return a "
        "structured read-only snapshot explaining heating/idle/off decisions, "
        "power shedding, safety, windows, presence, motion, auto-start/stop and "
        "underlying entities, including central configuration and inherited settings. "
        "FR: Déboguer, diagnostiquer ou dépanner un Versatile Thermostat. Retourne "
        "un état structuré en lecture seule expliquant chauffe/idle/off, délestage, "
        "sécurité, fenêtres, présence, mouvement, auto-start/stop et sous-jacents, "
        "avec la configuration centrale et les réglages hérités. "
        "Prefer specific_states.messages and reason fields over guessing."
    )
    integration = DOMAIN
    annotations = READ_ONLY_ANNOTATIONS

    def __init__(self, entity_ids: list[str]) -> None:
        """Initialize the tool."""
        self.parameters = probatio.Schema(
            {
                probatio.Required(
                    "entity_id",
                    description=(
                        "VTherm climate entity ID / entity_id climate du VTherm"
                    ),
                ): probatio.In(entity_ids),
            }
        )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """Return a structured diagnostic snapshot."""
        data = self.parameters(tool_input.tool_args)
        entity_id = data["entity_id"]

        state, error = _state_or_error(hass, entity_id)
        if error is not None:
            return error

        assert state is not None
        attributes = state.attributes
        specific_states = _section(attributes, "specific_states")
        central = await CentralConfigurationSnapshot.async_create(
            hass, llm_context, [entity_id]
        )

        sections = {
            section_name: section
            for section_name in DIAGNOSTIC_SECTIONS
            if (section := _section(attributes, section_name))
        }

        return llm.ToolResult(
            data={
                "entity_id": entity_id,
                "name": _json_safe(attributes.get("friendly_name")),
                "central_configuration": (
                    central.as_dict(entity_id)
                    if central else CentralConfigurationSnapshot.unavailable()
                ),
                "availability": state.state
                not in (STATE_UNAVAILABLE, STATE_UNKNOWN),
                "current": _compact_state(state),
                "reasons": {
                    "messages": specific_states.get("messages", []),
                    "hvac_off_reason": specific_states.get("hvac_off_reason"),
                    "hvac_mode_reason": specific_states.get("hvac_mode_reason"),
                    "should_device_be_active": specific_states.get(
                        "should_device_be_active"
                    ),
                    "device_actives": specific_states.get("device_actives", []),
                    "unavailable_underlying_entities": specific_states.get(
                        "unavailable_underlying_entities",
                        [],
                    ),
                    "temperature_slope": specific_states.get("temperature_slope"),
                    "is_sleeping": specific_states.get("is_sleeping"),
                    "is_recalculate_scheduled": specific_states.get(
                        "is_recalculate_scheduled"
                    ),
                },
                "feature_flags": {
                    "is_presence_configured": bool(
                        attributes.get("is_presence_configured", False)
                    ),
                    "is_motion_configured": bool(
                        attributes.get("is_motion_configured", False)
                    ),
                    "is_power_configured": bool(
                        attributes.get("is_power_configured", False)
                    ),
                    "is_window_configured": bool(
                        attributes.get("is_window_configured", False)
                    ),
                    "is_window_auto_configured": bool(
                        attributes.get("is_window_auto_configured", False)
                    ),
                    "is_safety_configured": bool(
                        attributes.get("is_safety_configured", False)
                    ),
                    "is_auto_start_stop_configured": bool(
                        attributes.get("is_auto_start_stop_configured", False)
                    ),
                    "is_over_switch": bool(
                        attributes.get("is_over_switch", False)
                    ),
                    "is_over_valve": bool(attributes.get("is_over_valve", False)),
                    "is_over_climate": bool(
                        attributes.get("is_over_climate", False)
                    ),
                    "is_over_climate_valve": bool(
                        attributes.get("is_over_climate_valve", False)
                    ),
                },
                "sections": _json_safe(sections),
                "support_resources": _support_resources(llm_context.language),
                "last_changed": state.last_changed.isoformat(),
                "last_updated": state.last_updated.isoformat(),
            }
        )


class GetVThermHistoryTool(llm.Tool):
    """Deliver recorded climate data for client-side CSV and charts."""

    name = f"{DOMAIN}__get_history"
    title = "VTherm history / Historique VTherm"
    description = (
        "FR: Utiliser pour 'fais-moi un graphe pro du thermostat cuisine annoté sur 48h', "
        "'trace température et consigne', 'montre la courbe' ou 'exporte en CSV'. "
        "EN: Use for requests to create a thermostat graph, annotated chart, temperature "
        "plot or CSV. Resolve the room with list_vtherms if needed, fetch the actual "
        "history and create the artifact on the client; do not substitute dashboard "
        "YAML/ApexCharts configuration unless explicitly requested. "
        "Read-only: retrieve recorded VTherm states, temperatures, targets, HVAC action "
        "and presets for CSV exports or graphs made by the client. All thermostat types. "
        "Provide start_time/end_time as ISO 8601 with timezone, at most 14 days per period. "
        "Fetch every page using next_offset and identical bounds before producing the "
        "requested CSV/chart. Null values mean missing recorded attributes, not zero. "
        "SmartPI/climate/valve history is allowed independently of TPI coefficient analysis. "
        "Only recorded climate fields are returned, not physical relay histories or "
        "SmartPI power percentages. Annotate recorded target/preset changes; never "
        "invent historical values from current state or present HVAC action as relay power. "
        "FR: historique Recorder pour exporter en CSV ou tracer un graphe côté client."
    )
    integration = DOMAIN
    annotations = READ_ONLY_ANNOTATIONS

    def __init__(self, entity_ids: list[str]) -> None:
        self.parameters = probatio.Schema(
            {
                probatio.Required("entity_id"): probatio.In(entity_ids),
                probatio.Required("start_time"): str,
                probatio.Required("end_time"): str,
                probatio.Optional("offset", default=0): probatio.All(
                    int, probatio.Range(min=0)
                ),
                probatio.Optional("limit", default=500): probatio.All(
                    int, probatio.Range(min=1, max=500)
                ),
            }
        )

    async def async_call(self, hass, tool_input, llm_context) -> llm.ToolResult:
        try:
            data = self.parameters(tool_input.tool_args)
        except (ValueError, TypeError, probatio.Invalid):
            return llm.ToolResult(data={"error": "invalid_parameters"}, error=True)
        entity_id = data["entity_id"]
        if entity_id not in _get_vtherm_entity_ids(hass, llm_context):
            return llm.ToolResult(data={"error": "entity_not_exposed"}, error=True)
        context = llm_context.context
        user = (
            await hass.auth.async_get_user(context.user_id)
            if context and context.user_id
            else None
        )
        if user is None or (
            not user.is_admin
            and not user.permissions.check_entity(entity_id, POLICY_READ)
        ):
            return llm.ToolResult(data={"error": "read_permission_denied"}, error=True)
        try:
            result = await async_export_history(
                hass,
                entity_id,
                data["start_time"],
                data["end_time"],
                data["offset"],
                data["limit"],
            )
        except ValueError as err:
            return llm.ToolResult(data={"error": str(err)}, error=True)
        except Exception:
            return llm.ToolResult(data={"error": "recorder_query_failed"}, error=True)
        return llm.ToolResult(data=result)


class SetVThermTemperatureTool(llm.Tool):
    """Set the target temperature of one exposed VTherm."""

    name = f"{DOMAIN}__set_temperature"
    title = "Set VTherm temperature / Régler la température VTherm"
    description = (
        "EN: Set the target temperature of one Versatile Thermostat using the "
        "standard Home Assistant climate.set_temperature service. "
        "FR: Règle la température de consigne d'un Versatile Thermostat via le "
        "service standard Home Assistant climate.set_temperature. "
        "This changes Home Assistant state / modifie l'état Home Assistant."
    )
    integration = DOMAIN
    annotations = WRITE_ANNOTATIONS

    def __init__(self, entity_ids: list[str]) -> None:
        """Initialize the tool."""
        self.parameters = probatio.Schema(
            {
                probatio.Required(
                    "entity_id",
                    description=(
                        "VTherm climate entity ID / entity_id climate du VTherm"
                    ),
                ): probatio.In(entity_ids),
                probatio.Required(
                    "temperature",
                    description=(
                        "Target temperature / température cible. The value must "
                        "be inside the entity min/max range."
                    ),
                ): probatio.Coerce(float),
            }
        )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """Set target temperature."""
        data = self.parameters(tool_input.tool_args)
        entity_id = data["entity_id"]
        temperature = float(data["temperature"])

        state, error = _state_or_error(hass, entity_id)
        if error is not None:
            return error

        assert state is not None

        if permission_error := await _control_permission_error(
            hass, llm_context, entity_id
        ):
            return permission_error

        minimum, maximum = _temperature_range(state.attributes)

        if minimum is not None and temperature < minimum:
            return llm.ToolResult(
                data={
                    "error": "Requested temperature is below the VTherm minimum.",
                    "entity_id": entity_id,
                    "requested_temperature": temperature,
                    "minimum_temperature": minimum,
                },
                error=True,
            )

        if maximum is not None and temperature > maximum:
            return llm.ToolResult(
                data={
                    "error": "Requested temperature is above the VTherm maximum.",
                    "entity_id": entity_id,
                    "requested_temperature": temperature,
                    "maximum_temperature": maximum,
                },
                error=True,
            )

        try:
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_TEMPERATURE,
                {
                    ATTR_ENTITY_ID: entity_id,
                    ATTR_TEMPERATURE: temperature,
                },
                blocking=True,
                context=llm_context.context,
            )
        except HomeAssistantError as err:
            return llm.ToolResult(
                data={
                    "error": f"Failed to set VTherm temperature: {err}",
                    "entity_id": entity_id,
                    "requested_temperature": temperature,
                },
                error=True,
            )

        return _write_result(
            action="set_temperature",
            requested={
                "entity_id": entity_id,
                "temperature": temperature,
            },
            state=hass.states.get(entity_id),
        )


class SetVThermPresetTool(llm.Tool):
    """Set the preset mode of one exposed VTherm."""

    name = f"{DOMAIN}__set_preset"
    title = "Set VTherm preset / Régler le preset VTherm"
    description = (
        "EN: Set a visible preset mode of one Versatile Thermostat using "
        "climate.set_preset_mode. "
        "FR: Sélectionne un preset visible d'un Versatile Thermostat via "
        "climate.set_preset_mode. The preset must be present in preset_modes."
    )
    integration = DOMAIN
    annotations = WRITE_ANNOTATIONS

    def __init__(self, entity_ids: list[str]) -> None:
        """Initialize the tool."""
        self.parameters = probatio.Schema(
            {
                probatio.Required(
                    "entity_id",
                    description=(
                        "VTherm climate entity ID / entity_id climate du VTherm"
                    ),
                ): probatio.In(entity_ids),
                probatio.Required(
                    "preset",
                    description=(
                        "Visible VTherm preset, e.g. eco, comfort, boost, frost, "
                        "activity, none / preset visible du VTherm"
                    ),
                ): str,
            }
        )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """Set preset mode."""
        data = self.parameters(tool_input.tool_args)
        entity_id = data["entity_id"]
        preset = data["preset"]

        state, error = _state_or_error(hass, entity_id)
        if error is not None:
            return error

        assert state is not None

        if permission_error := await _control_permission_error(
            hass, llm_context, entity_id
        ):
            return permission_error

        preset_modes = state.attributes.get("preset_modes")
        allowed_presets = (
            [str(item) for item in preset_modes]
            if isinstance(preset_modes, (list, tuple))
            else []
        )

        if preset not in allowed_presets:
            return llm.ToolResult(
                data={
                    "error": "Preset is not available on this VTherm.",
                    "entity_id": entity_id,
                    "requested_preset": preset,
                    "allowed_presets": allowed_presets,
                },
                error=True,
            )

        try:
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_PRESET_MODE,
                {
                    ATTR_ENTITY_ID: entity_id,
                    ATTR_PRESET_MODE: preset,
                },
                blocking=True,
                context=llm_context.context,
            )
        except HomeAssistantError as err:
            return llm.ToolResult(
                data={
                    "error": f"Failed to set VTherm preset: {err}",
                    "entity_id": entity_id,
                    "requested_preset": preset,
                },
                error=True,
            )

        return _write_result(
            action="set_preset",
            requested={
                "entity_id": entity_id,
                "preset": preset,
            },
            state=hass.states.get(entity_id),
        )


class SetVThermHvacModeTool(llm.Tool):
    """Set the HVAC mode of one exposed VTherm."""

    name = f"{DOMAIN}__set_hvac_mode"
    title = "Set VTherm HVAC mode / Régler le mode HVAC VTherm"
    description = (
        "EN: Set the HVAC mode of one Versatile Thermostat using "
        "climate.set_hvac_mode. "
        "FR: Règle le mode HVAC d'un Versatile Thermostat via "
        "climate.set_hvac_mode. The mode must be present in hvac_modes."
    )
    integration = DOMAIN
    annotations = WRITE_ANNOTATIONS

    def __init__(self, entity_ids: list[str]) -> None:
        """Initialize the tool."""
        self.parameters = probatio.Schema(
            {
                probatio.Required(
                    "entity_id",
                    description=(
                        "VTherm climate entity ID / entity_id climate du VTherm"
                    ),
                ): probatio.In(entity_ids),
                probatio.Required(
                    "hvac_mode",
                    description=(
                        "HVAC mode supported by the VTherm, e.g. heat, cool, off "
                        "/ mode HVAC supporté par le VTherm"
                    ),
                ): str,
            }
        )

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """Set HVAC mode."""
        data = self.parameters(tool_input.tool_args)
        entity_id = data["entity_id"]
        hvac_mode = data["hvac_mode"]

        state, error = _state_or_error(hass, entity_id)
        if error is not None:
            return error

        assert state is not None

        if permission_error := await _control_permission_error(
            hass, llm_context, entity_id
        ):
            return permission_error

        hvac_modes = state.attributes.get("hvac_modes")
        allowed_modes = (
            [str(item) for item in hvac_modes]
            if isinstance(hvac_modes, (list, tuple))
            else []
        )

        if hvac_mode not in allowed_modes:
            return llm.ToolResult(
                data={
                    "error": "HVAC mode is not available on this VTherm.",
                    "entity_id": entity_id,
                    "requested_hvac_mode": hvac_mode,
                    "allowed_hvac_modes": allowed_modes,
                },
                error=True,
            )

        try:
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_HVAC_MODE,
                {
                    ATTR_ENTITY_ID: entity_id,
                    ATTR_HVAC_MODE: hvac_mode,
                },
                blocking=True,
                context=llm_context.context,
            )
        except HomeAssistantError as err:
            return llm.ToolResult(
                data={
                    "error": f"Failed to set VTherm HVAC mode: {err}",
                    "entity_id": entity_id,
                    "requested_hvac_mode": hvac_mode,
                },
                error=True,
            )

        return _write_result(
            action="set_hvac_mode",
            requested={
                "entity_id": entity_id,
                "hvac_mode": hvac_mode,
            },
            state=hass.states.get(entity_id),
        )


# Absolute floors reflect the different usual coefficient scales (0.6 / 0.01
# in the configuration schema); a >=50% change also requires confirmation.
# These are confirmation thresholds, not assertions of thermal safety.
LARGE_CHANGE_INT_ABSOLUTE = 0.15
LARGE_CHANGE_EXT_ABSOLUTE = 0.01
LARGE_CHANGE_RELATIVE = 0.50
TPI_TOOL_DATA = f"{DOMAIN}_tpi_tools"


def _tpi_result(entity_id: str, stage: int, **data: Any) -> llm.ToolResult:
    """Consistent stage information and truthful mutation status."""
    failed = data.get("reason") is not None
    payload = {
        "entity_id": entity_id,
        "stage": ("check", "analysis", "application")[stage - 1],
        "stage_number": stage,
        "stage_total": 3,
        "state_changed": False,
        "status": "error" if failed else "success",
        **data,
    }
    if stage in (1, 2):
        payload.update(
            {
                "experimental": True,
                "verification_required_before_application": True,
                "recommendation_reliable": False,
                "experimental_notice": {
                    "fr": (
                        "Calcul expérimental : vérifier les hypothèses, les données et le "
                        "comportement du chauffage avant toute application. Ce couple "
                        "n'est pas un réglage optimal validé."
                    ),
                    "en": (
                        "Experimental calculation: verify assumptions, data and heating "
                        "behavior before any application. This pair is not a validated "
                        "optimal setting."
                    ),
                },
            }
        )
        warnings = list(payload.get("warnings", []))
        warnings.append("experimental_coefficients_verify_before_application")
        if (
            payload.get("sources", {}).get("heating_source_kind")
            == "valve_open_percent_command_proxy"
        ):
            warnings.append("valve_command_is_not_measured_heat")
            payload["heating_proxy_note"] = {
                "fr": (
                    "La commande d'ouverture enregistrée est un proxy, pas une mesure "
                    "du débit ni de la puissance thermique. Non-linéarité des vannes, "
                    "seuils d'ouverture, température d'eau, disponibilité chaudière, "
                    "équilibrage et délais peuvent biaiser les coefficients."
                ),
                "en": (
                    "The recorded opening command is a proxy, not measured flow or "
                    "thermal power. Valve nonlinearity, opening thresholds, water "
                    "temperature, boiler availability, balancing and delays can "
                    "bias coefficients."
                ),
            }
        regulation = payload.get("regulation") or {}
        if regulation.get("analysis_mode") == "adaptive_exploratory":
            warnings.append("adaptive_tpi_fixed_coefficient_assumption_not_met")
            payload["model_applicability"] = {
                "fixed_coefficient_assumption_met": False,
                "fr": "Auto-TPI ou continuous_kext est actif : calcul exploratoire tenté, mais l'hypothèse de coefficients fixes n'est pas respectée. Ne pas appliquer ce résultat sans validation indépendante.",
                "en": "Auto-TPI or continuous_kext is enabled at runtime: exploratory calculation attempted, but the fixed-coefficient assumption is not met. Do not apply without independent validation.",
            }
            if stage == 2:
                payload.setdefault("assessment", {})["coherence"] = "model_assumptions_not_met"
        payload["warnings"] = list(dict.fromkeys(warnings))
    if stage == 2 and "assessment" not in payload:
        payload["assessment"] = {"coherence": "not_computed", "validated_optimum": False, "reason": payload.get("reason")}
    if failed and payload["state_changed"] is False:
        payload["message"] = "No coefficient was changed. Aucun coefficient n'a été modifié."
        if payload["reason"] == "not_classic_tpi":
            payload["message"] = (
                "Compatibilité TPI non établie : consulter regulation.blocking_criterion "
                "et missing_information. TPI compatibility not established; see regulation. "
                "Aucun coefficient n'a été modifié."
            )
        if payload["reason"] == "unsupported_thermostat_type":
            payload["supported"] = False
            payload["message"] = (
                "L'analyse des coefficients TPI n'est pas encore disponible pour ce type "
                "de thermostat. Seuls over_switch, over_valve et over_climate_valve sont pris en charge. "
                "TPI history analysis is not yet supported "
                "for this thermostat type. Aucun coefficient n'a été modifié."
            )
    return llm.ToolResult(data=_json_safe(payload), error=failed)


def _tpi_coefficients(thermostat: Any) -> dict[str, float]:
    try:
        values = {
            "coef_int": float(thermostat.tpi_coef_int),
            "coef_ext": float(thermostat.tpi_coef_ext),
        }
    except (TypeError, ValueError) as err:
        raise IdentificationError("invalid_current_coefficients") from err
    if not all(math.isfinite(value) for value in values.values()):
        raise IdentificationError("invalid_current_coefficients")
    return values


def _tpi_comparison(previous: dict, requested: dict) -> dict:
    """Compare both coefficients using separate absolute floors."""
    result = {}
    for name, value in requested.items():
        before = previous[name]
        absolute = abs(value - before)
        relative = absolute / abs(before) if before else (None if absolute else 0.0)
        floor = LARGE_CHANGE_INT_ABSOLUTE if name == "coef_int" else LARGE_CHANGE_EXT_ABSOLUTE
        result[name] = {
            "previous": before,
            "requested": value,
            "absolute_delta": absolute,
            "relative_delta": relative,
            "percent_delta": ((value - before) / abs(before) * 100 if before else None),
            "large_change": absolute >= floor or (absolute > 0 and (relative is None or relative >= LARGE_CHANGE_RELATIVE)),
        }
    return result


class CheckTPIOptimizationTool(llm.Tool):
    """Check eligibility and usable Recorder coverage without fitting/bootstrap."""

    name = f"{DOMAIN}__check_tpi_optimization"
    title = "Check TPI optimization / Vérifier l'optimisation TPI"
    description = (
        "FR: Premier outil à utiliser pour 'les coefficients de mon thermostat sont-ils "
        "optimaux ?', 'mes coef sont-ils bien réglés ?' ou 'peux-tu vérifier le réglage TPI ?'. "
        "EN: Start here when asked whether thermostat/TPI coefficients are optimal, "
        "well tuned or need adjustment. Resolve the room with list_vtherms if needed. "
        "Read-only stage 1/3: announce verification, identify effective TPI regulation over_switch "
        "or over_valve or over_climate_valve and 7 to 14 usable days of Recorder history. "
        "Adaptive native TPI can be analyzed exploratorily with explicit model-assumption warnings. "
        "Experimental: verify before applying, including for switches. "
        "Valve opening commands are proxies, not measured heat. If eligible, call "
        "analyze_tpi_coefficients to calculate estimates; current values alone do not "
        "answer this question. Browser/dashboard access is not required. Report a refusal "
        "without bypassing it. Never change settings."
    )
    integration = DOMAIN
    annotations = READ_ONLY_ANNOTATIONS
    stage_number = 1

    def __init__(self, entity_ids: list[str]) -> None:
        self.parameters = probatio.Schema(
            {probatio.Required("entity_id"): probatio.In(entity_ids)}
        )

    async def async_call(self, hass, tool_input, llm_context) -> llm.ToolResult:
        data = self.parameters(tool_input.tool_args)
        entity_id = data["entity_id"]
        if entity_id not in _get_vtherm_entity_ids(hass, llm_context):
            return _tpi_result(
                entity_id,
                self.stage_number,
                reason="entity_not_exposed",
                eligible=False,
            )
        context = llm_context.context
        user = (
            await hass.auth.async_get_user(context.user_id)
            if context and context.user_id
            else None
        )
        if user is None or (
            not user.is_admin
            and not user.permissions.check_entity(entity_id, POLICY_READ)
        ):
            return _tpi_result(
                entity_id,
                self.stage_number,
                reason="read_permission_denied",
                eligible=False,
            )
        details = {}
        try:
            thermostat = TPIHistory.get_thermostat(hass, entity_id)
            details = {
                "thermostat_type": getattr(thermostat, "vtherm_type", None),
                "proportional_function": getattr(
                    thermostat, "proportional_function", None
                ),
            }
            details["regulation"] = TPIHistory.check_classic_tpi(thermostat, allow_adaptive=True)
            history = TPIHistory.from_thermostat(hass, thermostat)
            sources = history.sources
            details.update({"sources": sources, "regulation": sources.get("regulation"), "current": _tpi_coefficients(thermostat)})
            grid, coverage = await history.async_load()
            details["history"] = coverage
            history.require_history(coverage)
            if self.stage_number == 1:
                return _tpi_result(entity_id, 1, eligible=True, **details)
            identification = TPIIdentification(grid, sources["primary_resolution"])
            result = await hass.async_add_executor_job(identification.analyze)
            if result.get("proposed"):
                if result.get("model"):
                    result["current_nominal_response"] = TPIIdentification.nominal_response(result["model"], **details["current"])
                result["comparison"] = _tpi_comparison(
                    details["current"],
                    {key: result["proposed"][key] for key in ("coef_int", "coef_ext")},
                )
                large = [key for key, value in result["comparison"].items() if value["large_change"]]
                result["assessment"] = {
                    "coherence": "requires_verification" if large or result.get("warnings") else "no_inconsistency_detected_by_available_checks",
                    "validated_optimum": False,
                    "large_coefficient_changes": large,
                    "note": "Large changes are review flags, not proof that the fit or current settings are wrong. Les fortes variations nécessitent une vérification, pas une application automatique.",
                }
                if large:
                    result.setdefault("warnings", []).append("large_proposed_coefficient_change")
            return _tpi_result(entity_id, 2, **details, **result)
        except IdentificationError as err:
            if hasattr(err, "regulation"):
                details["regulation"] = err.regulation
            return _tpi_result(
                entity_id,
                self.stage_number,
                reason=err.reason,
                eligible=False,
                **details,
            )


class AnalyzeTPICoefficientsTool(CheckTPIOptimizationTool):
    """Read-only identification and bootstrap; never invoke any service."""

    name = f"{DOMAIN}__analyze_tpi_coefficients"
    title = "Analyze TPI coefficients / Analyser les coefficients TPI"
    description = (
        "FR: Calculer les coefficients quand l'utilisateur demande s'ils sont 'optimaux', "
        "'adaptés' ou 'bien réglés', après check_tpi_optimization réussi. "
        "EN: Calculate estimates for natural questions about optimal or well-tuned "
        "thermostat coefficients after a successful check_tpi_optimization. "
        "Read-only stage 2/3: announce analysis. Estimate native TPI coefficients from "
        "7 to 14 usable Recorder days, chronological validation, multiple resolutions "
        "and 24-hour block bootstrap. Supports over_switch, over_valve and over_climate_valve. "
        "FR: Calcul expérimental, à vérifier avant application pour les deux types. "
        "EN: Experimental calculation, verify before applying for both types. "
        "Valve commands are proxies, not measured flow or heat. "
        "Report exploratory estimates and uncalibrated intervals. "
        "Kalman is disabled pending validation. Use this MCP calculation rather than "
        "reading a dashboard or guessing from current coefficient values. "
        "Six hours is a nominal design preference, not an identified optimum. "
        "Attempt adaptive native TPI only as exploratory with explicit assumption warnings. "
        "Report coherence and large percentage changes. NEVER apply automatically."
    )
    stage_number = 2


class SetTPICoefficientsTool(llm.Tool):
    """Explicit, permission-checked writes through VTherm's existing service."""

    name = f"{DOMAIN}__set_tpi_coefficients"
    title = "Set TPI coefficients / Régler les coefficients TPI"
    description = (
        "Write stage 3/3. ONLY on an explicit user request, set coef_int and/or coef_ext "
        "for classic TPI using versatile_thermostat.set_tpi_parameters. Direct values "
        "need no analysis/history. Compare with current values. A large change returns "
        "a confirmation_token without applying anything. Show the comparison and ask "
        "the user for ADDITIONAL explicit confirmation before calling again with "
        "confirm_large_change=true and that token. Never self-confirm from an analysis."
    )
    integration = DOMAIN
    annotations = WRITE_ANNOTATIONS

    def __init__(self, entity_ids: list[str]) -> None:
        self.parameters = probatio.Schema(
            {
                probatio.Required("entity_id"): probatio.In(entity_ids),
                probatio.Optional("coef_int"): probatio.Coerce(float),
                probatio.Optional("coef_ext"): probatio.Coerce(float),
                probatio.Optional("confirm_large_change", default=False): bool,
                probatio.Optional("confirmation_token"): str,
            }
        )

    async def async_call(self, hass, tool_input, llm_context) -> llm.ToolResult:
        entity_id = tool_input.tool_args.get("entity_id", "")
        try:
            data = self.parameters(tool_input.tool_args)
        except (ValueError, TypeError, probatio.Invalid):
            return _tpi_result(entity_id, 3, reason="invalid_value")
        if entity_id not in _get_vtherm_entity_ids(hass, llm_context):
            return _tpi_result(entity_id, 3, reason="entity_not_exposed")
        if await _control_permission_error(hass, llm_context, entity_id):
            return _tpi_result(entity_id, 3, reason="permission_denied")
        requested = {key: data[key] for key in ("coef_int", "coef_ext") if key in data}
        if not requested or any(
            isinstance(tool_input.tool_args[key], bool)
            or not math.isfinite(value)
            or not 0 <= value <= (10 if key == "coef_int" else 1)
            for key, value in requested.items()
        ):
            return _tpi_result(entity_id, 3, reason="invalid_value")
        storage = hass.data.setdefault(
            TPI_TOOL_DATA, {"locks": {}, "confirmations": {}}
        )
        lock = storage["locks"].setdefault(entity_id, asyncio.Lock())
        async with lock:
            try:
                thermostat = TPIHistory.get_thermostat(hass, entity_id)
                TPIHistory.check_classic_tpi(thermostat)
                previous = _tpi_coefficients(thermostat)
            except IdentificationError as err:
                return _tpi_result(entity_id, 3, reason=err.reason, **({"regulation": err.regulation} if hasattr(err, "regulation") else {}))
            comparison = _tpi_comparison(previous, requested)
            large = any(value["large_change"] for value in comparison.values())
            details = {
                "previous": previous,
                "requested": requested,
                "comparison": comparison,
                "large_change": large,
            }
            key = (llm_context.context.user_id, entity_id)
            pending = storage["confirmations"].get(key)
            confirmed = (
                data["confirm_large_change"]
                and pending is not None
                and data.get("confirmation_token") == pending["token"]
                and pending["previous"] == previous
                and pending["requested"] == requested
                and time.monotonic() < pending["expires"]
            )
            if large and not confirmed:
                token = secrets.token_urlsafe(24)
                storage["confirmations"][key] = {
                    "token": token,
                    "previous": previous,
                    "requested": requested,
                    "expires": time.monotonic() + 600,
                }
                return _tpi_result(
                    entity_id,
                    3,
                    reason="large_change_confirmation_required",
                    confirmation_required=True,
                    confirmation_token=token,
                    **details,
                )
            storage["confirmations"].pop(key, None)
            try:
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_SET_TPI_PARAMETERS,
                    {
                        ATTR_ENTITY_ID: entity_id,
                        **{f"tpi_{key}": value for key, value in requested.items()},
                    },
                    blocking=True,
                    context=llm_context.context,
                )
            except HomeAssistantError as err:
                # A service can fail after partially applying a change.
                return _tpi_result(
                    entity_id,
                    3,
                    reason="service_call_failed",
                    state_changed=None,
                    message="Service failed; application is unknown. Re-read the thermostat before retrying.",
                    detail=str(err),
                    **details,
                )
            applied = None
            # The service persists config and can reload the entity. Re-resolve
            # the loaded object, never read a stale ConfigEntry or requested data.
            for _ in range(50):
                try:
                    applied = _tpi_coefficients(
                        TPIHistory.get_thermostat(hass, entity_id)
                    )
                except IdentificationError:
                    applied = None
                if applied is not None and all(
                    math.isclose(applied[key], value, rel_tol=1e-9, abs_tol=1e-9)
                    for key, value in requested.items()
                ):
                    return _tpi_result(
                        entity_id,
                        3,
                        applied=applied,
                        state_changed=applied != previous,
                        confirmation_required=False,
                        **details,
                    )
                await asyncio.sleep(0.1)
            return _tpi_result(
                entity_id,
                3,
                reason="readback_failed",
                applied=applied,
                state_changed=None,
                message="Requested values could not be verified. Re-read the thermostat before retrying.",
                **details,
            )


def _assistant_prompt(language: str | None) -> str:
    """Return instructions in the request language, with FR/EN tool semantics."""
    if _is_french(language):
        return (
            "Les outils Versatile Thermostat acceptent les demandes en français "
            "ou en anglais. Pour comprendre un comportement, commencer par "
            "versatile_thermostat__diagnose. Considérer specific_states.messages, "
            "hvac_off_reason et hvac_mode_reason comme les informations de "
            "diagnostic VTherm prioritaires et ne pas inventer de cause absente "
            "des données. Pour un debug ou diagnostic complexe, consulter si "
            "possible le site de documentation FR/EN indiqué dans support_resources "
            "selon la langue de la demande, et rappeler que l'analyseur de logs est disponible à "
            f"{LOG_ANALYZER}. Les outils set_temperature, set_preset et "
            "set_hvac_mode modifient réellement le VTherm : utiliser uniquement "
            "l'outil correspondant à la demande explicite de l'utilisateur et "
            "ne jamais remplacer une demande de diagnostic par une modification."
        )

    return (
        "Versatile Thermostat tools understand requests in English or French. "
        "For behavior analysis, start with versatile_thermostat__diagnose. Treat "
        "specific_states.messages, hvac_off_reason and hvac_mode_reason as the "
        "primary VTherm diagnostic information and do not invent causes that are "
        "not supported by returned data. For complex debugging or troubleshooting, "
        "consult the FR/EN documentation website from support_resources matching the "
        "user request language when possible, and mention the log analyzer available at "
        f"{LOG_ANALYZER}. The set_temperature, set_preset and set_hvac_mode tools "
        "really modify the VTherm: use them only when the user explicitly asks "
        "for the corresponding change, and never turn a diagnostic request into "
        "a modification."
    )


@callback
def async_get_tools(
    hass: HomeAssistant,
    llm_context: llm.LLMContext,
    api_id: str,
) -> LLMTools | None:
    """Return VTherm LLM tools for Home Assistant's Assist API."""
    if not should_expose_tools(hass, llm_context, api_id):
        return None

    entity_ids = _get_vtherm_entity_ids(hass, llm_context)
    if not entity_ids:
        return None

    return LLMTools(
        tools=[
            ListVThermsTool(),
            GetVThermStatusTool(entity_ids),
            DiagnoseVThermTool(entity_ids),
            GetVThermHistoryTool(entity_ids),
            *(
                [GetVThermLogsTool(READ_ONLY_ANNOTATIONS), GetVThermPluginsTool(READ_ONLY_ANNOTATIONS)]
                if any(_target(hass, llm_context, entity_id)[0] is not None for entity_id in entity_ids)
                else []
            ),
            SetVThermTemperatureTool(entity_ids),
            SetVThermPresetTool(entity_ids),
            SetVThermHvacModeTool(entity_ids),
            CheckTPIOptimizationTool(entity_ids),
            AnalyzeTPICoefficientsTool(entity_ids),
            SetTPICoefficientsTool(entity_ids),
        ],
        prompt=_assistant_prompt(llm_context.language)
        + (
            " Report central_configuration.configured and active, the thermostat's inheritance, "
            "central-mode and boiler participation in configuration reviews and diagnostics. "
            "Include relevant central and effective settings when inherited. Unknown visibility "
            "does not mean absence; central-mode participation alone does not prove inheritance "
            "or explain a fault. These reads never authorize configuration changes. "
            " For natural requests such as 'fais-moi un graphe pro du thermostat cuisine "
            "annoté sur 48h', 'trace température et consigne' or 'plot my thermostat', "
            "resolve the room if needed and call get_history for the requested period. "
            "Fetch all pages with fixed bounds, then create the actual requested chart/CSV "
            "on the client if supported. Annotate only recorded events; explain rendering "
            "limits if the client cannot produce a chart. Do not substitute ApexCharts or "
            "Lovelace YAML unless the user explicitly requests a dashboard card. "
            "History export supports SmartPI as well as classic TPI. Do not run coefficient "
            "analysis to make a chart. Report unavailable historical series; current "
            "SmartPI power or relay state cannot reconstruct their history. If get_history "
            "is absent from this connection, explain the missing-tool problem instead of "
            "claiming to have retrieved Recorder data. "
            " A natural question such as 'les coef du thermostat chambre parents sont-ils "
            "optimaux ?', 'sont-ils bien réglés ?' or 'are my thermostat coefficients "
            "optimal?' requests a read-only TPI calculation, not a settings change. "
            "Resolve the room/entity with list_vtherms if needed, call check_tpi_optimization "
            "then analyze_tpi_coefficients only if eligible, and report a refusal directly. "
            "Use these MCP tools for coefficient assessment even if a dashboard link is "
            "attached; browser access is not a prerequisite. If the tools are unavailable, "
            "explain that limitation without claiming to assess optimality from a dashboard. "
            "TPI workflow: announce Étape/Stage 1/3 verification before check_tpi_optimization, "
            "2/3 analysis before analyze_tpi_coefficients, 3/3 optional application only on an "
            "explicit user decision. No automatic application after analysis. Explain warnings; "
            "always describe estimates as experimental, requiring verification before application "
            "for over_switch as well as over_climate_valve, and intervals as uncalibrated. "
            "Include experimental_notice and heating_proxy_note in the user language. "
            "Valve commands do not measure flow or heat; water temperature, boiler availability, "
            "nonlinear response and delays may bias the pair. Explain that "
            "six hours is a nominal time constant (about 18 hours to 95%), not an optimum. "
            "Distinguish current/proposed nominal response and the experimental estimator. "
            "Direct explicit coefficient values "
            "need no history. For a large change show previous/requested values and obtain an "
            "additional explicit user confirmation before passing confirm_large_change and the "
            "returned confirmation_token. Never bypass a refusal with generic services."
        ),
    )
