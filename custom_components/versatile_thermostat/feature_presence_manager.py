""" Implements the Presence Feature Manager """

# pylint: disable=line-too-long

from typing import Any

from homeassistant.const import (
    STATE_ON,
    STATE_OFF,
    STATE_HOME,
    STATE_NOT_HOME,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    HomeAssistant,
    callback,
    Event,
)
from homeassistant.exceptions import TemplateError
from homeassistant.helpers.event import (
    TrackTemplate,
    TrackTemplateResult,
    async_track_template_result,
    async_track_entity_registry_updated_event,
    async_track_state_change_event,
    EventStateChangedData,
)
from homeassistant.helpers.template import Template

from vtherm_api.log_collector import get_vtherm_logger
from .const import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .commons import write_event_log
from .commons_type import ConfigData
from .vtherm_preset import VThermPreset

from .base_manager import BaseFeatureManager

_LOGGER = get_vtherm_logger(__name__)


class FeaturePresenceManager(BaseFeatureManager):
    """The implementation of the Presence feature"""

    unrecorded_attributes = frozenset(
        {
            "is_presence_configured",
            "presence_manager",
        }
    )

    def __init__(self, vtherm: Any, hass: HomeAssistant):
        """Init of a featureManager"""
        super().__init__(vtherm, hass)
        self._presence_state: str = STATE_UNAVAILABLE
        self._presence_sensor_entity_ids: list[str] = []
        self._presence_template: Template | None = None
        self._presence_template_state: str = STATE_UNKNOWN
        self._is_configured: bool = False

    @overrides
    def post_init(self, entry_infos: ConfigData):
        """Reinit of the manager"""
        self._presence_sensor_entity_ids = self._normalize_entity_ids(
            entry_infos.get(CONF_PRESENCE_SENSOR)
        )
        template_text = entry_infos.get(CONF_PRESENCE_TEMPLATE)
        if template_text is not None and not isinstance(template_text, str):
            raise TypeError("Presence template must be a string")
        template_text = template_text.strip() if template_text else ""
        self._presence_template = (
            Template(template_text, self.hass) if template_text else None
        )
        self._presence_template_state = STATE_UNKNOWN
        self._is_configured = bool(
            entry_infos.get(CONF_USE_PRESENCE_FEATURE, False)
            and (self._presence_sensor_entity_ids or self._presence_template)
        )
        self._presence_state = (
            STATE_UNKNOWN if self._is_configured else STATE_UNAVAILABLE
        )

    @overrides
    async def start_listening(self):
        """Start listening to the presence entities."""
        self.stop_listening()
        if self._is_configured:
            if self._presence_sensor_entity_ids:
                self.add_listener(
                    async_track_state_change_event(
                        self.hass,
                        self._presence_sensor_entity_ids,
                        self._presence_sensor_changed,
                    )
                )
                self.add_listener(
                    async_track_entity_registry_updated_event(
                        self.hass,
                        self._presence_sensor_entity_ids,
                        self._presence_entity_registry_updated,
                    )
                )
            if self._presence_template is not None:
                tracker = async_track_template_result(
                    self.hass,
                    [TrackTemplate(self._presence_template, None)],
                    self._presence_template_changed,
                )
                self.add_listener(tracker.async_remove)

    @overrides
    async def refresh_state(self) -> bool:
        """Tries to get the last state from the presence entities
        Returns True if a change has been made"""
        if not self._is_configured:
            return False

        entity_list_state = (
            self._aggregate_presence_state()
            if self._presence_sensor_entity_ids
            else None
        )
        if self._presence_template is not None:
            self._presence_template_state = self._render_presence_template()

        return await self._set_presence_state(
            self._combine_presence_states(
                entity_list_state, self._presence_template_state
                if self._presence_template is not None
                else None
            )
        )

    async def _presence_template_changed(
        self, _event: Event | None, updates: list[TrackTemplateResult]
    ) -> None:
        """Update the aggregate state when a tracked template result changes."""
        for update in updates:
            if update.template != self._presence_template:
                continue
            if isinstance(update.result, TemplateError):
                _LOGGER.warning(
                    "%s - Presence template could not be rendered: %s",
                    self,
                    update.result,
                )
            self._presence_template_state = self._template_result_to_state(
                update.result
            )

        entity_list_state = (
            self._aggregate_presence_state()
            if self._presence_sensor_entity_ids
            else None
        )
        await self._set_presence_state(
            self._combine_presence_states(
                entity_list_state, self._presence_template_state
            )
        )

    def _render_presence_template(self) -> str:
        """Render the configured template and convert its result to a presence state."""
        assert self._presence_template is not None
        try:
            result = self._presence_template.async_render(parse_result=True)
        except TemplateError as err:
            _LOGGER.warning(
                "%s - Presence template could not be rendered: %s",
                self,
                err,
            )
            return STATE_UNKNOWN
        return self._template_result_to_state(result)

    @staticmethod
    def _template_result_to_state(result: Any) -> str:
        """Map supported template results to the aggregate presence states."""
        if isinstance(result, bool):
            return STATE_ON if result else STATE_OFF
        if not isinstance(result, str):
            return STATE_UNKNOWN

        normalized_result = result.strip().casefold()
        if normalized_result in ("true", STATE_ON, STATE_HOME):
            return STATE_ON
        if normalized_result in ("false", STATE_OFF, STATE_NOT_HOME):
            return STATE_OFF
        return STATE_UNKNOWN

    @staticmethod
    def _combine_presence_states(
        entity_list_state: str | None, template_state: str | None
    ) -> str:
        """Combine configured presence sources using three-state OR semantics."""
        configured_states = [
            state
            for state in (entity_list_state, template_state)
            if state is not None
        ]
        if any(state == STATE_ON for state in configured_states):
            return STATE_ON
        if configured_states and all(
            state == STATE_OFF for state in configured_states
        ):
            return STATE_OFF
        return STATE_UNKNOWN

    @callback
    async def _presence_sensor_changed(self, event: Event[EventStateChangedData]):
        """Handle presence changes."""
        new_state = event.data.get("new_state")
        write_event_log(
            _LOGGER,
            self._vtherm,
            f"Presence entity changed to state {new_state.state if new_state else None}",
        )
        return await self.refresh_state()

    @callback
    def _presence_entity_registry_updated(self, event: Event):
        """Handle presence entity ID changes."""
        if event.data.get("action") != "update":
            return

        old_entity_id = event.data.get("old_entity_id")
        new_entity_id = event.data.get("entity_id")
        if (
            old_entity_id not in self._presence_sensor_entity_ids
            or not new_entity_id
        ):
            return

        self._update_renamed_entity(old_entity_id, new_entity_id)

    def _update_renamed_entity(
        self, old_entity_id: str, new_entity_id: str
    ) -> None:
        """Update a renamed presence entity ID in the config."""
        config_entry = self._vtherm.config_entry
        if self._vtherm.entry_infos.get(CONF_USE_PRESENCE_CENTRAL_CONFIG, False):
            from .vtherm_central_api import VersatileThermostatAPI

            vtherm_api = VersatileThermostatAPI.get_vtherm_api(self.hass)
            central_config = (
                vtherm_api.find_central_configuration()
                if vtherm_api is not None
                else None
            )
            if central_config is None:
                _LOGGER.warning(
                    "%s - Cannot persist renamed presence entity %s because the central configuration is unavailable",
                    self,
                    old_entity_id,
                )
                return
            config_entry = central_config

        if config_entry is None:
            _LOGGER.warning(
                "%s - Cannot persist renamed presence entity %s because its config entry is unavailable",
                self,
                old_entity_id,
            )
            return

        configured_entities = self._normalize_entity_ids(
            config_entry.data.get(CONF_PRESENCE_SENSOR)
        )
        if old_entity_id not in configured_entities:
            return

        renamed_entities = [
            new_entity_id if entity_id == old_entity_id else entity_id
            for entity_id in configured_entities
        ]
        updated_data = dict(config_entry.data)
        old_value = config_entry.data.get(CONF_PRESENCE_SENSOR)
        updated_data[CONF_PRESENCE_SENSOR] = (
            new_entity_id if isinstance(old_value, str) else renamed_entities
        )
        self.hass.config_entries.async_update_entry(
            config_entry,
            data=updated_data,
        )

    async def update_presence(self, new_state: str | None):
        """Update the presence state and update the VTherm state accordingly."""
        if new_state in (STATE_ON, STATE_HOME):
            presence_state = STATE_ON
        elif new_state in (STATE_OFF, STATE_NOT_HOME):
            presence_state = STATE_OFF
        else:
            presence_state = STATE_UNKNOWN

        return await self._set_presence_state(presence_state)

    def _aggregate_presence_state(self) -> str:
        """Get the current presence state from the configured entities."""
        all_absent = bool(self._presence_sensor_entity_ids)
        for entity_id in self._presence_sensor_entity_ids:
            state = self.hass.states.get(entity_id)
            if state is not None and state.state in (STATE_ON, STATE_HOME):
                return STATE_ON
            if state is None or state.state not in (STATE_OFF, STATE_NOT_HOME):
                all_absent = False

        return STATE_OFF if all_absent else STATE_UNKNOWN

    async def _set_presence_state(self, presence_state: str) -> bool:
        """Update the presence state and the VTherm state if it has changed."""
        if self._presence_state == presence_state:
            return False

        old_presence_state = self._presence_state
        self._presence_state = presence_state
        _LOGGER.info(
            "%s - Updating presence from %s to %s",
            self,
            old_presence_state,
            presence_state,
        )
        self._vtherm.requested_state.force_changed()
        await self._vtherm.update_states(True)
        return True

    @staticmethod
    def _normalize_entity_ids(configured_entities: Any) -> list[str]:
        """Return the presence entity IDs as a list."""
        if configured_entities is None:
            return []
        if isinstance(configured_entities, str):
            return [configured_entities] if configured_entities else []
        if isinstance(configured_entities, list) and all(
            isinstance(entity_id, str) and entity_id
            for entity_id in configured_entities
        ):
            return list(dict.fromkeys(configured_entities))
        raise ValueError("Presence entities must be an entity ID or a list of IDs")

    def add_custom_attributes(self, extra_state_attributes: dict[str, Any]):
        """Add some custom attributes"""
        extra_state_attributes.update(
            {
                "is_presence_configured": self._is_configured,
            }
        )
        if self._is_configured:
            presence_attributes = {
                "presence_sensor_entity_ids": self._presence_sensor_entity_ids.copy(),
                "presence_state": self._presence_state,
            }
            if len(self._presence_sensor_entity_ids) == 1:
                presence_attributes["presence_sensor_entity_id"] = (
                    self._presence_sensor_entity_ids[0]
                )
            extra_state_attributes["presence_manager"] = presence_attributes

    @overrides
    @property
    def is_configured(self) -> bool:
        """Return True of the presence is configured"""
        return self._is_configured

    @property
    def presence_state(self) -> str | None:
        """Return the current presence state STATE_ON, STATE_OFF, or STATE_UNKNOWN
        or STATE_UNAVAILABLE if not configured."""
        if not self._is_configured:
            return STATE_UNAVAILABLE
        return self._presence_state

    @property
    def is_absence_detected(self) -> bool:
        """Return true if configured sources confirm absence."""
        return self._is_configured and self._presence_state == STATE_OFF

    @property
    def is_detected(self) -> bool:
        """Return true only when the configured sources confirm presence."""
        return self._is_configured and self._presence_state == STATE_ON

    @property
    def presence_sensor_entity_id(self) -> str | None:
        """Return the entity ID if one presence entity is configured."""
        if len(self._presence_sensor_entity_ids) == 1:
            return self._presence_sensor_entity_ids[0]
        return None

    @property
    def presence_sensor_entity_ids(self) -> list[str]:
        """Return the configured presence entity IDs."""
        return self._presence_sensor_entity_ids.copy()

    def __str__(self):
        return f"PresenceManager-{self.name}"
