""" The API of Versatile Thermostat"""

import asyncio

from vtherm_api import InterfaceCentralBoilerRuntime
from vtherm_api.interfaces import InterfaceFeatureManagerFactory
from vtherm_api.log_collector import get_vtherm_logger
from vtherm_api.vtherm_api import VThermAPI
from homeassistant.config_entries import ConfigEntry
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.components.climate import ClimateEntity, DOMAIN as CLIMATE_DOMAIN
from homeassistant.components.number import NumberEntity

from .const import (
    DOMAIN,
    CONF_NAME,
    CONF_AUTO_REGULATION_EXPERT,
    CONF_SHORT_EMA_PARAMS,
    CONF_SAFETY_MODE,
    CONF_THERMOSTAT_TYPE,
    CONF_THERMOSTAT_CENTRAL_CONFIG,
    CONF_MAX_ON_PERCENT,
)

from .commons import read_device_model
from .feature_central_power_manager import FeatureCentralPowerManager
from .feature_central_boiler_manager import FeatureCentralBoilerManager

_LOGGER = get_vtherm_logger(__name__)


def async_update_entry_without_reload(hass: HomeAssistant, entry: ConfigEntry, data: dict) -> bool:
    """Save new data in a thermostat config entry without reloading it.

    For a caller that already applied the change to the running thermostat: the
    update listener sees skip_reload_on_config_update and keeps the entity (and
    its in-memory state) instead of rebuilding it. Return True if the data changed.
    """
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    if api:
        api.skip_reload_on_config_update = True
    try:
        return hass.config_entries.async_update_entry(entry, data=data)
    finally:
        if api:
            api.skip_reload_on_config_update = False


class VersatileThermostatAPI(VThermAPI):
    """The VersatileThermostatAPI"""

    def __init__(self) -> None:
        _LOGGER.debug("building a VersatileThermostatAPI")

        super().__init__()
        hass = self.hass

        self._expert_params = None
        self._short_ema_params = None
        self._safety_mode = None
        self._central_configuration = None
        self._central_mode_select = None
        self._central_mode_request_generation = 0
        self._central_mode_latest_request: tuple[str, str | None] | None = None
        self._central_mode_propagation_task: asyncio.Task | None = None
        # A dict that will store all Number entities which holds the temperature
        self._number_temperatures = dict()
        self._max_on_percent = None
        self._has_global_config = False
        self._central_power_manager = FeatureCentralPowerManager(hass, self)
        self._central_boiler_manager = FeatureCentralBoilerManager(hass, self)

        # the current time (for testing purpose)
        self._now = None

        # Flag to skip reload when a config entry update was already applied to the
        # running thermostat (see async_update_entry_without_reload). When True,
        # update_listener returns immediately without reloading the config entry.
        self.skip_reload_on_config_update: bool = False

    def register_feature_manager(self, factory: InterfaceFeatureManagerFactory) -> None:
        """Register a factory and let already started thermostats attach its manager."""
        super().register_feature_manager(factory)
        if CLIMATE_DOMAIN in self.hass.data:
            self.hass.async_create_task(self._async_attach_external_feature_managers())

    async def _async_attach_external_feature_managers(self) -> None:
        """Attach late managers without restarting the thermostat or its underlyings."""
        from .base_thermostat import BaseThermostat

        component: EntityComponent[ClimateEntity] | None = self.hass.data.get(CLIMATE_DOMAIN)
        if component is not None:
            await asyncio.gather(
                *(
                    entity.async_start_new_external_managers()
                    for entity in component.entities
                    if isinstance(entity, BaseThermostat)
                )
            )

    def find_central_configuration(self):
        """Search for a central configuration"""
        if not self._central_configuration:
            for config_entry in self.hass.config_entries.async_entries(DOMAIN):
                if (
                    config_entry.data.get(CONF_THERMOSTAT_TYPE) == CONF_THERMOSTAT_CENTRAL_CONFIG
                    and config_entry.disabled_by is None
                    and config_entry.state
                    not in (
                        ConfigEntryState.FAILED_UNLOAD,
                        ConfigEntryState.SETUP_ERROR,
                        ConfigEntryState.MIGRATION_ERROR,
                        ConfigEntryState.SETUP_RETRY,
                    )
                ):
                    self._central_configuration = config_entry
                    break
        return self._central_configuration

    def reset_central_config(self):
        """Reset the central configuration"""
        self._central_configuration = None

    def set_global_config(self, config):
        """Read the global configuration from configuration.yaml file"""
        _LOGGER.info("Read global config from configuration.yaml")

        self._has_global_config = True
        self._expert_params = config.get(CONF_AUTO_REGULATION_EXPERT)
        if self._expert_params:
            _LOGGER.debug("We have found expert params %s", self._expert_params)

        self._short_ema_params = config.get(CONF_SHORT_EMA_PARAMS)
        if self._short_ema_params:
            _LOGGER.debug("We have found short ema params %s", self._short_ema_params)

        self._safety_mode = config.get(CONF_SAFETY_MODE)
        if self._safety_mode:
            _LOGGER.debug("We have found safet_mode params %s", self._safety_mode)

        self._max_on_percent = config.get(CONF_MAX_ON_PERCENT)
        if self._max_on_percent:
            _LOGGER.debug(
                "We have found max_on_percent setting %s", self._max_on_percent
            )

    def register_temperature_number(
        self,
        config_id: str,
        preset_name: str,
        number_entity: NumberEntity,
    ):
        """Register the NumberEntity for a particular device / preset."""
        # Search for device_name into the _number_temperatures dict
        if not self._number_temperatures.get(config_id):
            self._number_temperatures[config_id] = dict()

        self._number_temperatures[config_id][preset_name] = number_entity

    def get_temperature_number_value(self, config_id, preset_name) -> float | None:
        """Returns the value of a previously registred NumberEntity which represent
        a temperature. If no NumberEntity was previously registred, then returns None"""
        entities = self._number_temperatures.get(config_id, None)
        if entities:
            entity = entities.get(preset_name, None)
            if entity:
                return entity.state
        return None

    async def init_vtherm_links(self, entry_id=None):
        """Initialize all VTherms entities links
        This method is called when HA is fully started (and all entities should be initialized)
        Or when we need to reload all VTherm links (with Number temp entities, central boiler, ...)
        If entry_id is set, only the VTherm of this entry will be reloaded
        """
        await self.central_boiler_manager.reload_central_boiler_binary_listener()
        await self.central_boiler_manager.reload_central_boiler_entities_list()
        # Initialization of all preset for all VTherm
        component: EntityComponent[ClimateEntity] = self._hass.data.get(
            CLIMATE_DOMAIN, None
        )
        if component:
            for entity in list(component.entities):
                # A little hack to test if the climate is a VTherm. Cannot use isinstance
                # due to circular dependency of BaseThermostat
                try:
                    if read_device_model(entity.device_info) == DOMAIN:
                        if entry_id is None or entry_id == entity.unique_id:
                            # A new entity does not know the selected central mode: set it before the first state calculation
                            if self._central_mode_select is not None:
                                await entity.check_central_mode(self._central_mode_select.state, None)  # pyright: ignore[reportAttributeAccessIssue]
                            await entity.async_startup(self.find_central_configuration())  # pyright: ignore[reportAttributeAccessIssue]
                except Exception as e:  # pylint: disable=broad-except
                    _LOGGER.error("Error searching/initializing entity %s: %s", entity.entity_id, e)

        # start listening for the central manager if not only one vtherm reload
        if not entry_id:
            await self.central_power_manager.start_listening()
            await self.central_boiler_manager.start_listening()
            await self.central_boiler_manager.notify_vtherms_started()

    async def init_vtherm_preset_with_central(self):
        """Init all VTherm presets when the VTherm uses central temperature"""
        # Initialization of all preset for all VTherm
        component: EntityComponent[ClimateEntity] = self._hass.data.get(
            CLIMATE_DOMAIN, None
        )
        if component:
            for entity in list(component.entities):
                if read_device_model(entity.device_info) == DOMAIN and entity.use_central_config_temperature:  # pyright: ignore[reportAttributeAccessIssue]
                    await entity.init_presets(self.find_central_configuration())  # pyright: ignore[reportAttributeAccessIssue]
                    entity.requested_state.force_changed()  # pyright: ignore[reportAttributeAccessIssue]
                    await entity.update_states(True)  # pyright: ignore[reportAttributeAccessIssue]

    def register_central_mode_select(self, central_mode_select):
        """Register the select entity which holds the central_mode"""
        self._central_mode_select = central_mode_select

    async def notify_central_mode_change(self, old_central_mode: str | None = None):
        """Notify all VTherm that the central_mode have change"""
        if self._central_mode_select is None:
            return

        new_central_mode = self._central_mode_select.state
        self._central_mode_request_generation += 1
        self._central_mode_latest_request = (new_central_mode, old_central_mode)

        if (
            self._central_mode_propagation_task is None
            or self._central_mode_propagation_task.done()
        ):
            self._central_mode_propagation_task = self.hass.async_create_task(
                self._async_propagate_central_mode(),
                "central mode propagation",
                eager_start=True,
            )

        await asyncio.shield(self._central_mode_propagation_task)

    async def _async_propagate_central_mode(self) -> None:
        """Propagate central mode changes concurrently, with the latest request winning."""
        while True:
            request = self._central_mode_latest_request
            if request is None:
                return

            new_central_mode, old_central_mode = request
            request_generation = self._central_mode_request_generation

            component: EntityComponent[ClimateEntity] = self.hass.data[CLIMATE_DOMAIN]
            notifications = []
            for entity in list(component.entities):
                if read_device_model(entity.device_info) == DOMAIN:
                    _LOGGER.debug(
                        "Changing the central_mode. We have find %s to update",
                        entity.name,
                    )
                    notifications.append(
                        entity.check_central_mode(
                            new_central_mode,
                            old_central_mode,
                        )
                    )

            results = await asyncio.gather(*notifications, return_exceptions=True)
            for entity, result in zip(
                [
                    entity
                    for entity in list(component.entities)
                    if read_device_model(entity.device_info) == DOMAIN
                ],
                results,
            ):
                if isinstance(result, BaseException):
                    _LOGGER.error(
                        "Central mode change failed for VTherm %s: %s",
                        entity.name,
                        result,
                    )

            if request_generation == self._central_mode_request_generation:
                return

    def add_entry(self, entry: ConfigEntry):
        """Add a new entry"""
        name = entry.data.get(CONF_NAME)
        _LOGGER.debug("%s - Add the entry %s - %s", name, entry.entry_id, name)
        # Add the entry in hass.data
        self.hass.data[DOMAIN][entry.entry_id] = entry

    def remove_entry(self, entry: ConfigEntry):
        """Remove an entry"""
        name = entry.data.get(CONF_NAME)
        _LOGGER.debug("%s - Remove the entry %s - %s", name, entry.entry_id, name)
        self.hass.data[DOMAIN].pop(entry.entry_id)
        # If not more entries are preset, remove the API
        if len([val for val in self.hass.data[DOMAIN].values() if isinstance(val, ConfigEntry)]) == 0:
            # The plugin registrations live in the API instance: keep it while plugins are registered
            # (else a reload of the last entry would lose them until the next HA restart)
            registrations = len(self.list_feature_managers()) + len(self.list_prop_algorithms()) + (1 if self.get_central_boiler_decider() is not None else 0)
            if registrations > 0:
                _LOGGER.debug("No more entries but %d plugin registration(s) -> Keep the API in DOMAIN", registrations)
            elif self._has_global_config:
                _LOGGER.debug("No more entries but a global config is set -> Keep the API in DOMAIN")
            else:
                _LOGGER.debug("No more entries-> Remove the API from DOMAIN")
                if DOMAIN in self.hass.data:
                    self.hass.data.pop(DOMAIN)

    @property
    def self_regulation_expert(self):
        """Get the self regulation params"""
        return self._expert_params

    @property
    def short_ema_params(self):
        """Get the short EMA params in expert mode"""
        return self._short_ema_params

    @property
    def safety_mode(self):
        """Get the safety_mode params"""
        return self._safety_mode

    @property
    def max_on_percent(self):
        """Get the max_open_percent params"""
        return self._max_on_percent

    @property
    def central_mode(self) -> str | None:
        """Get the current central mode or None"""
        if self._central_mode_select:
            return self._central_mode_select.state
        else:
            return None

    @property
    def central_power_manager(self) -> any:
        """Returns the central power manager"""
        return self._central_power_manager

    @property
    def central_boiler_manager(self) -> any:
        """Returns the central boiler manager"""
        return self._central_boiler_manager

    def _get_central_boiler_runtime(self) -> InterfaceCentralBoilerRuntime:
        """The central boiler as the vtherm_api facade reaches it: a registered decider is asked at each decision"""
        return self._central_boiler_manager.decision
