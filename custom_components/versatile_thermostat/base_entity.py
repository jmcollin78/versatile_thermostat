""" A base class for all VTherm entities"""

import logging
from vtherm_api.log_collector import get_vtherm_logger
from datetime import timedelta
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback, Event
from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import DOMAIN as CLIMATE_DOMAIN
from homeassistant.const import EntityCategory
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import (
    async_call_later,
    async_track_entity_registry_updated_event,
    async_track_state_change_event,
)


from .const import DOMAIN, DEVICE_MANUFACTURER

from .base_thermostat import BaseThermostat

_LOGGER = get_vtherm_logger(__name__)


class VersatileThermostatBaseEntity(Entity):
    """A base class for all entities"""

    _my_climate: BaseThermostat
    hass: HomeAssistant
    _config_id: str
    _device_name: str

    def __init__(self, hass: HomeAssistant, config_id, device_name) -> None:
        """The CTOR"""
        self.hass = hass
        self._config_id = config_id
        self._device_name = device_name
        # self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._my_climate = None
        self._cancel_call = None
        self._cancel_climate_listeners: list[CALLBACK_TYPE] = []
        self._attr_has_entity_name = True

    @property
    def should_poll(self) -> bool:
        """Do not poll for those entities"""
        return False

    @property
    def my_climate(self) -> BaseThermostat | None:
        """Returns my climate if found"""
        if not self._my_climate:
            self._my_climate = self.find_my_versatile_thermostat()
            if self._my_climate:
                # Only the first time
                self.my_climate_is_initialized()
        return self._my_climate

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device info."""
        return DeviceInfo(
            entry_type=None,
            identifiers={(DOMAIN, self._config_id)},
            name=self._device_name,
            manufacturer=DEVICE_MANUFACTURER,
            model=DOMAIN,
        )

    def find_my_versatile_thermostat(self) -> BaseThermostat:
        """Find the underlying climate entity"""
        try:
            component: EntityComponent[ClimateEntity] = self.hass.data[CLIMATE_DOMAIN]
            for entity in list(component.entities):
                # _LOGGER.debug("Device_info is %s", entity.device_info)
                if entity.device_info == self.device_info:
                    # _LOGGER.debug("Found %s!", entity)
                    return entity
        except KeyError:
            pass

        return None

    @callback
    async def async_added_to_hass(self):
        """Listen to my climate state change"""

        @callback
        def cancel_pending_climate_lookup():
            """Cancel a pending climate lookup retry."""
            if self._cancel_call:
                self._cancel_call()
                self._cancel_call = None

        self.async_on_remove(cancel_pending_climate_lookup)
        self.async_on_remove(self._stop_listening_my_climate)

        # Check delay condition
        async def try_find_climate(_):
            _LOGGER.debug(
                "%s - Calling VersatileThermostatBaseEntity.async_added_to_hass", self
            )
            mcl = self.my_climate
            if mcl:
                cancel_pending_climate_lookup()
                self._listen_my_climate(mcl.entity_id)
            else:
                _LOGGER.debug("%s - no entity to listen. Try later", self)
                self._cancel_call = async_call_later(
                    self.hass, timedelta(seconds=1), try_find_climate
                )

        await try_find_climate(None)

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Let Home Assistant change the entity_id in place.

        Nothing of these entities is keyed on their own entity_id.
        """
        super().async_entity_id_changed(old_entity_id)

    @callback
    def _listen_my_climate(self, climate_entity_id: str) -> None:
        """Listen to the state changes of my climate and to its entity_id changes."""
        self._stop_listening_my_climate()
        self._cancel_climate_listeners = [
            async_track_state_change_event(
                self.hass,
                [climate_entity_id],
                self.async_my_climate_changed,
            ),
            # Renaming the climate does not re-add this entity: the listeners must
            # move to the new entity_id of the climate.
            async_track_entity_registry_updated_event(
                self.hass,
                [climate_entity_id],
                self._async_my_climate_registry_updated,
            ),
        ]

    @callback
    def _stop_listening_my_climate(self) -> None:
        """Release the listeners on my climate."""
        for cancel in self._cancel_climate_listeners:
            cancel()
        self._cancel_climate_listeners = []

    @callback
    def _async_my_climate_registry_updated(self, event: Event) -> None:
        """Follow an entity_id change of my climate."""
        if event.data["action"] == "update" and "old_entity_id" in event.data:
            self._listen_my_climate(event.data["entity_id"])

    @callback
    def my_climate_is_initialized(self):
        """Called when the associated climate is initialized"""
        return

    @callback
    async def async_my_climate_changed(
        self, event: Event
    ):  # pylint: disable=unused-argument
        """Called when my climate have change
        This method aims to be overridden to take the status change
        """
        return

    @property
    def entity_category(self):
        if not self.my_climate:
            return EntityCategory.DIAGNOSTIC
        return None

    def __str__(self) -> str:
        if self._my_climate is not None:
            return f"{self._my_climate}-{self.__class__.__name__}"
        else:
            return f"UnknownVTherm-{self.__class__.__name__}"
