# pylint: disable=unused-argument, line-too-long, too-many-lines, broad-exception-caught

"""Underlying entities classes"""
import math
import re
from typing import Any, Dict, List, Optional, Tuple, TypeVar
from collections.abc import Callable
from datetime import datetime, timedelta

from enum import StrEnum

from homeassistant.const import ATTR_ENTITY_ID, ATTR_SUPPORTED_FEATURES, ATTR_TEMPERATURE, STATE_ON, STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfTemperature
from homeassistant.core import State

from homeassistant.exceptions import ServiceNotFound

from homeassistant.core import HomeAssistant, CALLBACK_TYPE, Context, ServiceResponse
from homeassistant.components.climate import (
    ATTR_CURRENT_HUMIDITY,
    ATTR_CURRENT_TEMPERATURE,
    ATTR_FAN_MODE,
    ATTR_FAN_MODES,
    ATTR_HVAC_ACTION,
    ATTR_HVAC_MODES,
    ATTR_MAX_TEMP,
    ATTR_MIN_TEMP,
    ATTR_SWING_HORIZONTAL_MODE,
    ATTR_SWING_HORIZONTAL_MODES,
    ATTR_SWING_MODE,
    ATTR_SWING_MODES,
    ATTR_TARGET_TEMP_HIGH,
    ATTR_TARGET_TEMP_LOW,
    ATTR_TARGET_TEMP_STEP,
    ClimateEntityFeature,
    DOMAIN as CLIMATE_DOMAIN,
    HVACAction,
    HVACMode,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_FAN_MODE,
    SERVICE_SET_HUMIDITY,
    SERVICE_SET_SWING_MODE,
    SERVICE_SET_SWING_HORIZONTAL_MODE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    SERVICE_SET_TEMPERATURE,
)

from homeassistant.components.number import SERVICE_SET_VALUE

from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from vtherm_api import UnderlyingCommandKind, UnderlyingCommandOutcome, ValveCommand, ValveCommandCause, ValveWriteRequest
from vtherm_api.log_collector import get_vtherm_logger
from .opening_degree_algorithm import OpeningClosingDegreeCalculation
from .commons import is_finite_number, round_to_nearest


from .const import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .vtherm_hvac_mode import VThermHvacMode, from_ha_hvac_mode, to_legacy_ha_hvac_mode
from .keep_alive import IntervalCaller
from .vtherm_central_api import VersatileThermostatAPI
from .underlying_state_manager import UnderlyingStateManager
from .underlying_command import async_call_underlying_service, async_report_climate_command, async_report_service_outcome, async_send_climate_command, command_context
from .operation_context import restore_operation_context
from .inhibition_manager import CommandGate, InhibitionManager
from .hvac_action import is_active_hvac_action, normalize_hvac_action

resend_delay_sec = 2
# Maximum number of mode repairs between two hvac_mode commands sent by VTherm, so a device that
# keeps refusing the mode is not hammered forever.
MAX_MODE_REPAIR_ATTEMPTS = 3
# The repair counter restarts when the last mode repair is older than this. A device that falls back to off
# within seconds of each repair stays under the cap, a device that is off once in a while is repaired again.
MODE_REPAIR_STABLE_SEC = 300

_LOGGER = get_vtherm_logger(__name__)


class UnderlyingEntityType(StrEnum):
    """All underlying device type"""

    # A switch
    SWITCH = "switch"

    # a climate
    CLIMATE = "climate"

    # a valve
    VALVE = "valve"

    # a direct valve regulation
    VALVE_REGULATION = "valve_regulation"

# ----------------------------------------------------------------
# UnderlyingEntity
# ----------------------------------------------------------------
class UnderlyingEntity:
    """Represent a underlying device which could be a switch or a climate"""

    def __init__(
        self,
        hass: HomeAssistant,
        thermostat: Any,
        entity_type: UnderlyingEntityType,
        entity_id: str,
    ) -> None:
        """Initialize the underlying entity"""
        self._hass: HomeAssistant = hass
        self._thermostat: Any = thermostat
        self._type: UnderlyingEntityType = entity_type
        self._entity_id: str = entity_id
        self._power_reservation_key = entity_id
        self._hvac_mode: VThermHvacMode | None = None
        self._on_cycle_start_callbacks: list[Callable] = []
        self._last_command_sent_datetime: datetime = dt_util.utc_from_timestamp(0)
        # Use UnderlyingStateManager to track underlying entity state
        self._state_manager: UnderlyingStateManager = UnderlyingStateManager(self._hass, on_change=self._underlying_changed)
        self._is_initialized: bool = False
        self._api = VersatileThermostatAPI.get_vtherm_api(hass)

    def register_cycle_callback(self, on_start: Callable):
        """Register a callback for cycle start"""
        self._on_cycle_start_callbacks.append(on_start)

    def __str__(self):
        return str(self._thermostat) + "-" + self._entity_id

    @property
    def entity_id(self):
        """The entity id represented by this class"""
        return self._entity_id

    @property
    def last_command_sent_datetime(self) -> datetime:
        """Return the time of the last successfully sent command."""
        return self._last_command_sent_datetime

    @property
    def power_reservation_key(self) -> str:
        """Return the stable power reservation key for this underlying."""
        return self._power_reservation_key

    @property
    def entity_type(self) -> UnderlyingEntityType:
        """The entity type represented by this class"""
        return self._type

    @property
    def is_initialized(self) -> bool:
        """True if the underlying is initialized and have received a non None state"""
        return self._is_initialized

    def startup(self):
        """Startup the Entity. Listen to the underlying state changes"""
        # starts listening and can provide the initial cached state.
        self._state_manager.add_underlying_entities([self._entity_id])

    @staticmethod
    def _is_unavailable(state: Optional[State]) -> bool:
        """True if the state is absent or is unavailable / unknown"""
        return state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)

    async def _underlying_changed(self, entity_id: str, new_state: Optional[State], old_state: Optional[State] = None):
        """Handle underlying state change notified by UnderlyingStateManager.

        `new_state` may be None when the entity is removed/unavailable.
        Runs the initial state checks when all underlying entities are initialized.
        """
        _LOGGER.debug("%s - --------> Underlying state change received: '%s'", self, new_state)

        # If not yet initialized and we received a valid initial state, run initial checks
        if not self.is_initialized:
            # Check if we have a valid state for all underlying entities for the first time
            if self._state_manager.is_all_states_initialized:
                self._is_initialized = True
                _LOGGER.debug("%s - All underlying states are now initialized", self)
                await self.check_initial_state()
                # if all underlying of the vtherm are initialized, notify the parent thermostat
                if self._thermostat.is_initialized:
                    await self._thermostat.init_underlyings_completed(self._entity_id)
                return
            else:
                _LOGGER.debug("%s - Underlying state still not yet initialized", self)
        specific_states = (self._thermostat.extra_state_attributes or {}).get("specific_states", {})
        if (
            self._thermostat.hvac_action != self._thermostat.calculate_hvac_action()
            or self._is_unavailable(old_state) != self._is_unavailable(new_state)
            or specific_states.get("device_actives") != self._thermostat.device_actives
            or specific_states.get("devices_calling_for_boiler") != self._thermostat.devices_calling_for_boiler
        ):
            self._thermostat.update_custom_attributes()
            self._thermostat.async_write_ha_state()

        # update the sensor which count the number of active devices is vtherm is used by central boiler
        if (
            self._thermostat.is_used_by_central_boiler
            and self._api.central_boiler_manager is not None
            and self._api.central_boiler_manager.nb_device_active_for_boiler_entity is not None
        ):
            await self._api.central_boiler_manager.nb_device_active_for_boiler_entity.calculate_nb_active_devices(None)

    async def set_hvac_mode(self, hvac_mode: VThermHvacMode, command_cause: str | None = None):
        """Set the HVACmode"""
        self._hvac_mode = hvac_mode
        return

    async def set_temperature(self, temperature, max_temp, min_temp):
        """Set the target temperature"""
        return

    # This should be the correct way to handle turn_off and turn_on but this breaks the unit test
    # will an not understandable error: TypeError: object MagicMock can't be used in 'await' expression
    async def turn_off(self):
        """Turn off the underlying equipement.
        Need to be overriden"""
        return NotImplementedError

    async def turn_on(self):
        """Turn off the underlying equipement.
        Need to be overriden"""
        return NotImplementedError

    def remove_entity(self):
        """Remove the underlying entity"""
        self._on_cycle_start_callbacks.clear()
        # Stop the state manager listener for this entity
        self._state_manager.stop()

    async def check_initial_state(self):
        """Prevent the underlying to be on but thermostat is off"""
        return NotImplementedError

    def is_command_blocked(self, domain: str, service: str) -> bool:
        """Issue #2087 - the single command gate: True if the command must be dropped"""
        manager = getattr(self._thermostat, "inhibition_manager", None)
        return isinstance(manager, InhibitionManager) and manager.blocks_command(self, domain, service)

    async def async_inhibition_stop(self):
        """Issue #2087 - the entry stop, sent whatever the reported state is"""
        await self.turn_off()

    async def async_inhibition_resync(self):
        """Issue #2087 - before the exit reconciliation, resynchronize the caches
        that dropped commands may have updated"""

    async def async_inhibition_exit_seed(self):
        """Issue #2087 - at unset time, before the exit reconciliation and even if the
        VTherm is not ready yet: rerun the bootstrap commands the closed gate dropped"""

    def on_inhibition_gate_opened(self):
        """Issue #2087 - the gate opened after commands were dropped during the exit"""

    # override to be able to mock the call
    def call_later(
        self, hass: HomeAssistant, delay_sec: int, called_method
    ) -> CALLBACK_TYPE:
        """Call the method after a delay"""
        return async_call_later(hass, delay_sec, called_method)

    async def hass_services_async_call(
        self,
        domain: str,
        service: str,
        service_data: dict[str, Any] | None = None,
        blocking: bool = False,
        context: Context | None = None,
        target: dict[str, Any] | None = None,
        return_response: bool = False,
    ) -> ServiceResponse:
        """Wrapper for HASS service calls"""
        response, outcome = await async_call_underlying_service(self, domain, service, service_data, blocking, context, target, return_response)
        await async_report_service_outcome(self, domain, service, service_data, outcome)
        return response

    def clamp_sent_value(self, value) -> float:
        """capping of the value send to the underlying eqt"""
        return value

    async def check_overpowering(self) -> bool:
        """Check that a underlying can be turned on, else
        activate the overpowering state of the VTherm associated.
        Returns True if the check is ok (no overpowering needed)"""
        ret, _ = await self._thermostat.power_manager.check_power_available(
            self.power_reservation_key
        )
        if not ret:
            _LOGGER.debug("%s - overpowering is detected", self)
            await self._thermostat.power_manager.set_overpowering(True)
            return False

        return True

    async def send_value_to_number(self, number_entity_id: str, value: int):
        """Send a value to a number entity"""
        try:
            data = {"value": value}
            target = {ATTR_ENTITY_ID: number_entity_id}
            domain = number_entity_id.split(".")[0]
            await self.hass_services_async_call(
                domain=domain,
                service=SERVICE_SET_VALUE,
                service_data=data,
                target=target,
            )
        except ServiceNotFound as err:
            _LOGGER.error(err)
            # This could happens in unit test if input_number domain is not yet loaded
            # raise err

    @property
    def hvac_mode(self) -> VThermHvacMode | None:
        """Return the current hvac_mode"""
        return self._hvac_mode

    @property
    def is_on_part_running(self) -> bool | None:
        """Whether the underlying is in its commanded ON cycle part, if known."""
        return None

    @property
    def should_device_be_active(self) -> bool | None:
        """If the underlying device should currently be active.
        Need to be overriden"""
        return NotImplementedError

    @property
    def is_device_active(self) -> bool | None:
        """If the underlying device is currently active.
        Need to be overriden"""
        return NotImplementedError

    @property
    def hvac_action(self) -> HVACAction:
        """Calculate a hvac_action"""
        raise NotImplementedError

    @property
    def is_inversed(self):
        """Tells if the switch command should be inversed"""
        return False

    @property
    def state_manager(self) -> UnderlyingStateManager:
        """Return the underlying state manager"""
        return self._state_manager

    # For testing compatibility
    @property
    def _last_known_underlying_state(self) -> Optional[State]:
        """Return the last known underlying state"""
        return self._state_manager.get_state(self._entity_id)

    @property
    def last_change(self) -> datetime | None:
        """Return the last_changed datetime of the underlying device if known."""
        state = self._state_manager.get_state(self._entity_id)
        return state.last_changed if state else None

    async def check_and_repair(self) -> bool:
        """Check if the underlying device state matches the desired state and repair if needed.
        Returns True if a repair was performed."""
        should_be_active = self.should_device_be_active
        is_active = self.is_device_active

        _LOGGER.debug("%s - Checking if underlying state needs repair. should_be_on=%s, is_on=%s", self, should_be_active, is_active)

        if should_be_active is None or is_active is None:
            return False

        if should_be_active == is_active:
            return False

        if should_be_active:
            await self.turn_on()
        else:
            await self.turn_off()
        return True


# ----------------------------------------------------------------
# UnderlyingSwitch
# ----------------------------------------------------------------
class UnderlyingSwitch(UnderlyingEntity):
    """Represent a underlying switch"""

    def __init__(
        self, hass: HomeAssistant, thermostat: Any, switch_entity_id: str, keep_alive_sec: float, vswitch_on: str = None, vswitch_off: str = None
    ) -> None:
        """Initialize the underlying switch"""

        super().__init__(
            hass=hass,
            thermostat=thermostat,
            entity_type=UnderlyingEntityType.SWITCH,
            entity_id=switch_entity_id,
        )
        self._on_time_sec = 0
        self._off_time_sec = 0
        self._new_on_time_sec = 0
        self._new_off_time_sec = 0
        self._is_removed = False
        self._keep_alive = IntervalCaller(hass, keep_alive_sec)
        self._vswitch_on = vswitch_on.strip() if vswitch_on else None
        self._vswitch_off = vswitch_off.strip() if vswitch_off else None
        self._domain = self._entity_id.split(".")[0]
        # build command
        command, data, state_on = self.build_command(use_on=True)
        self._on_command = {"command": command, "data": data, "state": state_on}
        command, data, state_off = self.build_command(use_on=False)
        self._off_command = {"command": command, "data": data, "state": state_off}

        # the underlying is cycling with on_percent > 0
        self._should_be_on = False

        # true if the on part of the cycle is running. Off if the off part is running
        self._is_on_part_running: bool | None = None

    def _get_observed_state(self) -> bool | None:
        """Decode the cached state using the configured logical command values."""
        state = self._state_manager.get_state(self._entity_id)
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None

        on_state = self._on_command.get("state")
        off_state = self._off_command.get("state")
        if on_state == off_state:
            return None
        if state.state == on_state:
            return True
        if state.state == off_state:
            return False
        return None

    def _adopt_observed_state_if_unset(self) -> bool:
        """Adopt the current logical observation once, without issuing a command."""
        if self._is_on_part_running is not None:
            return False

        observed_state = self._get_observed_state()
        if observed_state is None:
            return False

        self._is_on_part_running = observed_state
        return True

    @overrides
    async def _underlying_changed(self, entity_id: str, new_state: Optional[State], old_state: Optional[State] = None):
        """Adopt the first known logical state without sending a command."""
        self._adopt_observed_state_if_unset()
        await super()._underlying_changed(entity_id, new_state, old_state)

    @overrides
    @property
    def is_inversed(self) -> bool:
        """Tells if the switch command should be inversed"""
        return self._thermostat.is_inversed

    @property
    def keep_alive_sec(self) -> float:
        """Return the switch keep-alive interval in seconds."""
        return self._keep_alive.interval_sec

    @overrides
    def startup(self):
        super().startup()
        self._keep_alive.set_async_action(self._keep_alive_callback)

    # @overrides this breaks some unit tests TypeError: object MagicMock can't be used in 'await' expression
    async def set_hvac_mode(self, hvac_mode: VThermHvacMode, command_cause: str | None = None) -> bool:
        """Set the HVACmode. Returns true if something have change"""

        if hvac_mode == VThermHvacMode_OFF:
            # Also when a turn_on is still in flight: HA may still show the switch off
            if self.is_device_active is True or self._is_on_part_running is True:
                await self.turn_off()

        if self.hvac_mode != hvac_mode:
            await super().set_hvac_mode(hvac_mode, command_cause=command_cause)
            self._calculate_should_be_on()
            return True
        else:
            return False

    def _calculate_should_be_on(self, should_be_on: bool | None = None) -> bool:
        """Calculate and update the _should_be_on flag"""
        self._should_be_on = self._hvac_mode in [VThermHvacMode_HEAT, VThermHvacMode_COOL] and self._on_time_sec > 0

        return self._should_be_on

    @property
    def should_device_be_active(self) -> bool:
        """If the toggleable device is currently active."""
        return self._calculate_should_be_on()

    @property
    def is_on_part_running(self) -> bool | None:
        """Whether the switch is in its commanded ON cycle part, if known."""
        return self._is_on_part_running

    @property
    def is_device_active(self) -> bool | None:
        """If the toggleable device is currently active."""
        if not self.is_initialized:
            return None
        return self._get_observed_state()

    async def check_initial_state(self):
        """Prevent the underlying to be on but thermostat is off"""
        hvac_mode = self._thermostat.vtherm_hvac_mode

        if hvac_mode == VThermHvacMode_OFF and self.is_device_active:
            _LOGGER.info(
                "%s - The hvac mode is OFF, but the underlying device is ON. Turning off device %s",
                self,
                self._entity_id,
            )
            await self.turn_off()
        # elif hvac_mode != VThermHvacMode_OFF and not is_device_active:
        # it is normal, the cycle could be started later or in off phase

    async def _keep_alive_callback(self):
        """Keep alive: Turn on if already turned on, turn off if already turned off."""
        timer = self._keep_alive.backoff_timer
        if self._is_on_part_running is None:
            return

        state: State | None = self._hass.states.get(self._entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            if timer.is_ready():
                _LOGGER.warning(
                    "%s - Entity %s is not available (state: %s). Will keep trying " "keep alive calls, but won't log this condition every time.",
                    self,
                    self._entity_id,
                    state.state if state else "None",
                )
            return

        if timer.in_progress:
            timer.reset()
            _LOGGER.warning("%s - Entity %s has recovered (state: %s).", self, self._entity_id, state.state)
        await (self.turn_on() if self._is_on_part_running else self.turn_off())

    def build_command(self, use_on: bool) -> Tuple[str, Dict[str, str]]:
        """Build a command and returns a command and a dict as data"""

        value = None
        data = {ATTR_ENTITY_ID: self._entity_id}
        take_on = (use_on and not self.is_inversed) or (not use_on and self.is_inversed)
        vswitch = self._vswitch_on if take_on else self._vswitch_off
        if vswitch:
            pattern = r"^(?P<command>[^\s/]+)(?:/(?P<argument>[^\s:]+)(?::(?P<value>[^\s]+))?)?$"
            match = re.match(pattern, vswitch)

            if match:
                # Extraire les groupes nommés
                command = match.group("command")
                argument = match.group("argument")
                value = match.group("value")
                if argument is not None and value is not None:
                    data.update({argument: value})
            else:
                raise ValueError(f"Invalid input format: {vswitch}. Must be conform to 'command[/argument[:value]]'")

        else:
            command = SERVICE_TURN_ON if take_on else SERVICE_TURN_OFF

        if value is None:
            value = STATE_ON if take_on else STATE_OFF

        return command, data, value

    async def turn_off(self):
        """Turn heater toggleable device off."""
        self._keep_alive.cancel()  # Cancel early to avoid a turn_on/turn_off race condition
        if self.is_command_blocked(self._domain, self._off_command.get("command")):
            if self._thermostat.inhibition_manager.command_gate is CommandGate.CLOSED:
                self._thermostat.power_manager.sub_power_consumption_to_central_power_manager(self.power_reservation_key)
            return
        _LOGGER.debug("%s - Stopping underlying entity %s", self, self._entity_id)

        command = self._off_command.get("command")
        data = self._off_command.get("data")
        try:
            try:
                self._thermostat.power_manager.sub_power_consumption_to_central_power_manager(self.power_reservation_key)
                _LOGGER.debug("%s - Sending command %s with data=%s", self, command, data)
                await self._hass.services.async_call(self._domain, command, data)
                self._last_command_sent_datetime = self._thermostat.now
                self._is_on_part_running = False
                self._keep_alive.set_async_action(self._keep_alive_callback)
            except Exception:
                self._keep_alive.cancel()
                raise
        except ServiceNotFound as err:
            _LOGGER.error(err)

    async def turn_on(self):
        """Turn heater toggleable device on."""
        self._keep_alive.cancel()  # Cancel early to avoid a turn_on/turn_off race condition
        if self.is_command_blocked(self._domain, self._on_command.get("command")):
            return False
        _LOGGER.debug("%s - Starting underlying entity %s", self, self._entity_id)

        if not await self.check_overpowering():
            self._thermostat.requested_state.force_changed()
            if self._thermostat.proportional_function == PROPORTIONAL_FUNCTION_TPI:
                await self._thermostat.update_states(force=True, _control_heating=False)
            else:
                await self._thermostat.update_states(force=True)
            return False

        command = self._on_command.get("command")
        data = self._on_command.get("data")
        try:
            try:
                self._thermostat.power_manager.add_power_consumption_to_central_power_manager(self.power_reservation_key)
                _LOGGER.debug("%s - Sending command %s with data=%s", self, command, data)
                await self._hass.services.async_call(self._domain, command, data)
                self._last_command_sent_datetime = self._thermostat.now
                self._is_on_part_running = True
                self._keep_alive.set_async_action(self._keep_alive_callback)
                return True
            except Exception:
                self._keep_alive.cancel()
                raise
        except ServiceNotFound as err:
            _LOGGER.error(err)

    @overrides
    def remove_entity(self):
        """Remove the entity"""
        self._is_removed = True
        self._keep_alive.cancel()
        super().remove_entity()

    @overrides
    async def async_inhibition_resync(self):
        """The dropped commands left the keep-alive cancelled. Follow the real state"""
        observed_state = self.is_device_active
        if observed_state is not None:
            self._is_on_part_running = observed_state
        self.on_inhibition_gate_opened()

    @overrides
    def on_inhibition_gate_opened(self):
        """A dropped turn_on/turn_off cancelled the keep-alive: re-arm it"""
        if not self._is_removed:
            self._keep_alive.set_async_action(self._keep_alive_callback)

    def hvac_action(self) -> HVACAction:
        """Calculate a hvac_action based on the current state and should_be_on"""
        if not self.is_initialized:
            return HVACAction.OFF

        return HVACAction.HEATING if self.should_device_be_active is True else HVACAction.OFF

    async def check_and_repair(self) -> bool:
        """Check if the underlying device state matches the desired state and repair if needed.
        Returns True if a repair was performed."""

        should_be_on = self._is_on_part_running
        is_on = self.is_device_active

        if should_be_on is None or is_on is None:
            return False

        if should_be_on == is_on:
            return False

        if should_be_on:
            if self._thermostat.hvac_mode == HVACMode.OFF:
                _LOGGER.debug(
                    "%s - Skipping switch ON repair because thermostat HVAC mode is OFF (expected=%s, observed=%s)",
                    self,
                    should_be_on,
                    is_on,
                )
                return False
            if self._thermostat.on_percent == 0:
                _LOGGER.debug(
                    "%s - Skipping switch ON repair because thermostat demand is zero (expected=%s, observed=%s)",
                    self,
                    should_be_on,
                    is_on,
                )
                return False
            await self.turn_on()
        else:
            await self.turn_off()
        return True


# ----------------------------------------------------------------
# UnderlyingClimate
# ----------------------------------------------------------------
class UnderlyingClimate(UnderlyingEntity):
    """Represent a underlying climate"""

    def __init__(
        self,
        hass: HomeAssistant,
        thermostat: Any,
        climate_entity_id: str,
    ) -> None:
        """Initialize the underlying climate"""

        super().__init__(
            hass=hass,
            thermostat=thermostat,
            entity_type=UnderlyingEntityType.CLIMATE,
            entity_id=climate_entity_id,
        )
        self._last_sent_temperature: Optional[float] = None
        self._last_off_sent_datetime: Optional[datetime] = None
        self._cancel_set_fan_mode_later: Optional[Callable[[], None]] = None
        self._cancel_set_temperature_later: Optional[Callable[[], None]] = None
        # True when the heat/cool stored in _hvac_mode is not yet on the wire: it travels with the next set_temperature
        self._mode_not_sent: bool = False
        # Operation that decided the pending mode, reported when the mode really leaves with the set_temperature
        self._mode_operation = None
        self._mode_repair_attempts: int = 0
        self._mode_repair_warned: bool = False
        self._last_mode_repair_at: datetime | None = None
        self._min_sync_entity: float = None
        self._max_sync_entity: float = None
        self._step_sync_entity: float = None

    async def set_hvac_mode(self, hvac_mode: VThermHvacMode, command_cause: str | None = None) -> bool:
        """Set the HVACmode of the underlying climate. Returns true if something have change"""
        operation = command_context(self, command_cause)
        hvac_mode = self._thermostat.get_underlying_hvac_mode(hvac_mode)
        state = self._state_manager.get_state(self._entity_id)
        if state is None:
            await async_report_climate_command(self, UnderlyingCommandKind.HVAC_MODE, str(hvac_mode), UnderlyingCommandOutcome.BLOCKED, operation)
            return False

        if state.state == to_ha_hvac_mode(hvac_mode) and self._hvac_mode == hvac_mode:
            _LOGGER.debug(
                "%s - hvac_mode is already is requested state %s. Do not send any command",
                self,
                hvac_mode,
            )
            await async_report_climate_command(self, UnderlyingCommandKind.HVAC_MODE, str(hvac_mode), UnderlyingCommandOutcome.ALREADY_IN_PLACE, operation)
            return False

        is_sleep_mode_command = (
            self._thermostat.is_sleeping
            and self._thermostat.have_valve_regulation
            and self._thermostat.requested_hvac_mode == VThermHvacMode_SLEEP
            and hvac_mode
            == self._thermostat.get_underlying_hvac_mode(VThermHvacMode_SLEEP)
        )

        # Entering sleep keeps a directly regulated climate open, even when the power budget is exceeded.
        if (
            hvac_mode in (VThermHvacMode_HEAT, VThermHvacMode_COOL)
            and not is_sleep_mode_command
            and not await self.check_overpowering()
        ):
            await async_report_climate_command(self, UnderlyingCommandKind.HVAC_MODE, str(hvac_mode), UnderlyingCommandOutcome.SHED, operation)
            return False

        if operation is not None and self.is_command_blocked(CLIMATE_DOMAIN, SERVICE_SET_HVAC_MODE):
            await async_report_climate_command(self, UnderlyingCommandKind.HVAC_MODE, str(hvac_mode), UnderlyingCommandOutcome.BLOCKED, operation)
            return False

        # Always cancel a pending delayed temperature resend, whatever the new mode is.
        # Otherwise a HEAT -> OFF sequence within resend_delay_sec would send a set_temperature
        # to an underlying that is now off, which turns some devices (e.g. Sonoff TRVZB) back on.
        if self._cancel_set_temperature_later:
            self._cancel_set_temperature_later()
            self._cancel_set_temperature_later = None

        await super().set_hvac_mode(hvac_mode)

        # Set before sending: a device may report its own setpoint before the call returns
        self._last_off_sent_datetime = self._thermostat.now if hvac_mode == VThermHvacMode_OFF else None

        # Issue #2181 - notify external managers just before the command is really sent
        if not self.is_command_blocked(CLIMATE_DOMAIN, SERVICE_SET_HVAC_MODE):
            _LOGGER.debug("%s - calling the before-hvac-mode hook: hvac_mode=%s current=%s cause=%s", self, hvac_mode, state.state, command_cause)
            await self._thermostat.external_manager.async_before_underlying_hvac_mode(self._entity_id, hvac_mode, state.state, command_cause)
        else:
            _LOGGER.debug("%s - before-hvac-mode hook not called: %s.%s is blocked", self, CLIMATE_DOMAIN, SERVICE_SET_HVAC_MODE)

        if hvac_mode in (VThermHvacMode_HEAT, VThermHvacMode_COOL) and command_cause != COMMAND_CAUSE_RECALIBRATION:
            if not self.is_command_blocked(CLIMATE_DOMAIN, SERVICE_SET_HVAC_MODE):
                # Do not send a mode command here: the forced regulation that follows sends a set_temperature
                # in the same cycle, and two concurrent calls let some devices rebuild the second one from a
                # stale "off" state. The mode travels with that set_temperature instead.
                self._mode_not_sent = True
                self._mode_operation = operation
                self._mode_repair_attempts = 0
                self._mode_repair_warned = False

            # After a restart, check 2 sec later that the device really is in the expected mode (lazy SonoffTRVZB)
            async def repair_later(_):
                self._cancel_set_temperature_later = None
                with restore_operation_context(self._thermostat, operation):
                    await self._thermostat.repair_incorrect_state_manager.run_deferred_repair(lambda: self._repair(command_cause))

            self._cancel_set_temperature_later = async_call_later(self._hass, resend_delay_sec, repair_later)
        else:
            # A recalibration only writes the valves after this command: no set_temperature follows to carry
            # the mode, so it is sent at once and awaited before the valves move
            self._mode_not_sent = False
            self._mode_operation = None
            data = {ATTR_ENTITY_ID: self._entity_id, "hvac_mode": to_legacy_ha_hvac_mode(hvac_mode)}
            await async_send_climate_command(self, SERVICE_SET_HVAC_MODE, data, operation, blocking=command_cause == COMMAND_CAUSE_RECALIBRATION)

        return True

    async def _repair(self, command_cause: str | None = None):
        """Re-establish the expected mode and the setpoint once the device had time to settle.
        When the device is not in the expected mode, the mode and the temperature are sent one after the other
        and awaited, so that the device cannot rebuild the second command from a stale state."""
        expected_mode = self._thermostat.get_underlying_hvac_mode(self._thermostat.vtherm_hvac_mode)
        if expected_mode not in (VThermHvacMode_HEAT, VThermHvacMode_COOL):
            return

        state = self._state_manager.get_state(self._entity_id)
        if self._is_unavailable(state):
            return

        temperature = self.last_sent_temperature
        if temperature is None:
            temperature = getattr(self._thermostat, "regulated_target_temperature", None)
        if temperature is None:
            temperature = self._thermostat.target_temperature
        if temperature is None:
            return

        # A mode still pending can only leave with a set_temperature: read it before it is cleared
        mode_was_pending = self._mode_not_sent
        # The mode is delivered by this repair, so the temperature call must stay plain
        self._mode_not_sent = False
        self._mode_operation = None
        mode_sent = state.state != to_ha_hvac_mode(expected_mode)
        target_temp = self.clamp_sent_value(temperature)
        if not mode_sent and not mode_was_pending and self.is_setpoint_reported(target_temp):
            _LOGGER.debug("%s - the underlying is in %s and already reports the setpoint %s. Nothing to repair", self, expected_mode, target_temp)
            await async_report_climate_command(self, UnderlyingCommandKind.TARGET_TEMPERATURE, target_temp, UnderlyingCommandOutcome.ALREADY_IN_PLACE, command_context(self, command_cause))
            return
        if mode_sent:
            self._mode_repair_attempts += 1
            self._last_mode_repair_at = self._thermostat.now
            _LOGGER.warning("%s - the underlying is %s instead of %s. Repair attempt %d", self, state.state, expected_mode, self._mode_repair_attempts)
            await self.hass_services_async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_HVAC_MODE,
                {ATTR_ENTITY_ID: self._entity_id, "hvac_mode": to_legacy_ha_hvac_mode(expected_mode)},
                blocking=True,
            )
        # Blocking after a mode command so that the device cannot rebuild the setpoint from a stale state
        await self.set_temperature(temperature, None, None, command_cause=command_cause, blocking=mode_sent)

    @overrides
    async def async_inhibition_stop(self):
        """Send hvac_mode OFF, even if the underlying reports it is already off"""
        self._cancel_delayed_commands()
        self._hvac_mode = VThermHvacMode_OFF
        self._last_off_sent_datetime = self._thermostat.now
        data = {ATTR_ENTITY_ID: self._entity_id, "hvac_mode": to_legacy_ha_hvac_mode(VThermHvacMode_OFF)}
        await self.hass_services_async_call(CLIMATE_DOMAIN, SERVICE_SET_HVAC_MODE, data)

    @overrides
    async def async_inhibition_resync(self):
        """Follow the real hvac_mode and target temperature of the underlying"""
        self._cancel_delayed_commands()
        state = self._state_manager.get_state(self._entity_id)
        self._hvac_mode = None if self._is_unavailable(state) else VThermHvacMode(state.state)
        self._last_sent_temperature = self.underlying_target_temperature

    def _cancel_delayed_commands(self):
        """Cancel the delayed set_fan_mode and set_temperature"""
        self._mode_not_sent = False
        self._mode_operation = None
        if self._cancel_set_fan_mode_later:
            self._cancel_set_fan_mode_later()
            self._cancel_set_fan_mode_later = None
        if self._cancel_set_temperature_later:
            self._cancel_set_temperature_later()
            self._cancel_set_temperature_later = None

    @overrides
    def remove_entity(self):
        """Remove the entity"""
        if self._cancel_set_fan_mode_later:
            self._cancel_set_fan_mode_later()
            self._cancel_set_fan_mode_later = None
        if self._cancel_set_temperature_later:
            self._cancel_set_temperature_later()
            self._cancel_set_temperature_later = None
        super().remove_entity()

    @property
    def should_device_be_active(self):
        """If the toggleable device is currently active."""
        return self.hvac_mode != VThermHvacMode_OFF and self.hvac_action not in [
            HVACAction.IDLE,
            HVACAction.OFF,
            None,
        ]

    @property
    def is_device_active(self):
        """If the toggleable device is currently active."""
        state = self._state_manager.get_state(self._entity_id)
        if state is None:
            return None

        hvac_mode = self.hvac_mode
        if hvac_mode is None or str(hvac_mode) in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return False

        return is_active_hvac_action(self.hvac_action)

    async def check_initial_state(self):
        """Prevent the underlying to be on but thermostat is off"""
        underlying_state = self._state_manager.get_state(self._entity_id)
        underlying_hvac_mode = from_ha_hvac_mode(underlying_state.state) if underlying_state else None
        self._hvac_mode = underlying_hvac_mode

        is_device_active = underlying_state.state not in [HVACMode.OFF, STATE_UNAVAILABLE, STATE_UNKNOWN]
        hvac_mode = self._thermostat.vtherm_hvac_mode

        if hvac_mode == VThermHvacMode_OFF and is_device_active:
            _LOGGER.info(
                "%s - The hvac mode is OFF, but the underlying device is ON. Turning off device %s",
                self,
                self._entity_id,
            )
            await self.set_hvac_mode(hvac_mode)
        elif hvac_mode != VThermHvacMode_OFF and not is_device_active:
            _LOGGER.info(
                "%s - The hvac mode is %s, but the underlying device is not ON. Turning on device %s if needed",
                self,
                hvac_mode,
                self._entity_id,
            )
            await self.set_hvac_mode(hvac_mode)

    async def _underlying_changed(self, entity_id: str, new_state: Optional[State], old_state: Optional[State] = None):
        """Handle underlying state change notified by UnderlyingStateManager, then notify the plugins.

        The state that completes the initialization is not an observation.
        """
        was_initialized = self.is_initialized
        try:
            await self._handle_climate_change(entity_id, new_state, old_state)
        finally:
            if was_initialized and (self._thermostat.accepts_external_demands or self._is_unavailable(new_state)):
                await self._thermostat.external_manager.async_on_underlying_changed(self, old_state, new_state)

    async def _handle_climate_change(self, entity_id: str, new_state: Optional[State], old_state: Optional[State]):
        """`new_state` may be None when the entity is removed/unavailable.
        Runs the initial state checks when all underlying entities are initialized.
        """
        await super()._underlying_changed(entity_id, new_state, old_state)
        if new_state is None:
            cancel_candidate = getattr(self._thermostat, "_cancel_underlying_temperature_candidate", None)
            if callable(cancel_candidate):
                cancel_candidate(self._entity_id)
            return
        if not self.is_initialized:
            return

        # Check if one attributes has changed that could impact the thermostat
        new_hvac_mode = VThermHvacMode(new_state.state)
        old_hvac_mode = VThermHvacMode(old_state.state) if old_state else None
        new_hvac_action = new_state.attributes.get(ATTR_HVAC_ACTION) if new_state.attributes else None
        old_hvac_action = old_state.attributes.get(ATTR_HVAC_ACTION) if old_state and old_state.attributes else None
        new_fan_mode = new_state.attributes.get(ATTR_FAN_MODE) if new_state.attributes else None
        new_target_temp = new_state.attributes.get(ATTR_TEMPERATURE) if new_state.attributes else None
        old_target_temp = old_state.attributes.get(ATTR_TEMPERATURE) if old_state and old_state.attributes else None

        if new_target_temp is not None and not is_finite_number(new_target_temp):
            new_target_temp = None

        # Ignore new target temperature when out of range
        if (
            not new_target_temp is None
            and not self._thermostat.min_temp is None
            and not self._thermostat.max_temp is None
            and not (self._thermostat.min_temp <= new_target_temp <= self._thermostat.max_temp)
        ):
            _LOGGER.debug(
                "%s - underlying sent a target temperature (%s) which is out of configured min/max range (%s / %s). The value will be ignored",
                self,
                new_target_temp,
                self._thermostat.min_temp,
                self._thermostat.max_temp,
            )
            new_target_temp = None

        if new_target_temp == old_target_temp:
            new_target_temp = None

        # Forget event when the event holds no real changes
        if new_hvac_mode == self._thermostat.hvac_mode:
            new_hvac_mode = None
        if new_hvac_action == old_hvac_action:
            new_hvac_action = None
        if new_fan_mode == self._thermostat.fan_mode:
            new_fan_mode = None
        if new_hvac_mode is None and new_hvac_action is None and new_target_temp is None and new_fan_mode is None:
            _LOGGER.debug(
                "%s - a underlying state change event is received but no real change have been found. Forget the event",
                self,
            )
            return

        await self._thermostat.underlying_changed(self, new_hvac_mode, new_hvac_action, new_target_temp, new_fan_mode, new_state, old_state)

        # Schedule a mode repair when the underlying reports off while heat or cool is expected.
        # This repairs a state the device chose, so it follows the repair_incorrect_state option.
        # The number of repairs is bounded between two hvac_mode commands sent by VTherm, unless the
        # last repair is older than MODE_REPAIR_STABLE_SEC.
        # Done after the thermostat: when it adopts the reported mode, the expected mode becomes off and no repair is scheduled
        expected_mode = self._thermostat.get_underlying_hvac_mode(self._thermostat.vtherm_hvac_mode)
        if expected_mode not in (VThermHvacMode_HEAT, VThermHvacMode_COOL):
            return

        # Seeing the expected mode does not rearm the cap: a device that accepts the mode and falls back to off
        # a moment later would be repaired forever
        if new_state.state != STATE_OFF or self._cancel_set_temperature_later or not self._thermostat.repair_incorrect_state_manager.is_configured:
            return

        # The thermostat adopted the reported off: the current state follows once update_states has run
        if self._thermostat.requested_hvac_mode == VThermHvacMode_OFF:
            return

        # A device that stayed in order since the last repair gets a fresh series
        if self._last_mode_repair_at is not None and self._thermostat.now - self._last_mode_repair_at > timedelta(seconds=MODE_REPAIR_STABLE_SEC):
            self._mode_repair_attempts = 0
            self._mode_repair_warned = False

        if self._mode_repair_attempts >= MAX_MODE_REPAIR_ATTEMPTS:
            if not self._mode_repair_warned:
                self._mode_repair_warned = True
                _LOGGER.warning("%s - the underlying keeps reporting off instead of %s after %d repairs. Giving up", self, expected_mode, MAX_MODE_REPAIR_ATTEMPTS)
            return

        async def repair_later(_):
            self._cancel_set_temperature_later = None
            await self._thermostat.repair_incorrect_state_manager.run_deferred_repair(self._repair)

        self._cancel_set_temperature_later = async_call_later(self._hass, resend_delay_sec, repair_later)

    async def set_fan_mode(self, fan_mode):
        """Set new target fan mode."""
        if not self.is_initialized:
            return

        data = {
            ATTR_ENTITY_ID: self._entity_id,
            "fan_mode": fan_mode,
        }

        if self._cancel_set_fan_mode_later:
            self._cancel_set_fan_mode_later()
            self._cancel_set_fan_mode_later = None

        delay: float = resend_delay_sec
        now = self._thermostat.now
        last_command_sent = self._last_command_sent_datetime

        if now > last_command_sent + timedelta(seconds=delay):
            await self.hass_services_async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_FAN_MODE,
                data,
            )

            return

        # Add a delay if last command was sent less than delay seconds ago
        # Some AC units (e.g. Daikin) do not handle multiple consecutive commands well
        _LOGGER.debug(
            "%s - #1458 - Delaying command set_fan_mode for underlying %s by %.2fs",
            self,
            self._entity_id,
            delay,
        )

        async def callback_set_fan_mode(_):
            await self.set_fan_mode(fan_mode)

        self._cancel_set_fan_mode_later = async_call_later(self._hass, delay, callback_set_fan_mode)

    async def set_humidity(self, humidity: int):
        """Set new target humidity."""
        _LOGGER.info("%s - Set humidity: %s", self, humidity)
        if not self.is_initialized:
            return
        data = {
            ATTR_ENTITY_ID: self._entity_id,
            "humidity": humidity,
        }

        await self.hass_services_async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_HUMIDITY,
            data,
        )

    async def set_swing_mode(self, swing_mode):
        """Set new target swing operation."""
        _LOGGER.info("%s - Set swing mode: %s", self, swing_mode)
        if not self.is_initialized:
            return
        data = {
            ATTR_ENTITY_ID: self._entity_id,
            "swing_mode": swing_mode,
        }

        await self.hass_services_async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_SWING_MODE,
            data,
        )

    async def set_swing_horizontal_mode(self, swing_horizontal_mode):
        """Set new target swing horizontal operation."""
        _LOGGER.info("%s - Set swing horizontal mode: %s", self, swing_horizontal_mode)
        if not self.is_initialized:
            return
        data = {
            ATTR_ENTITY_ID: self._entity_id,
            "swing_horizontal_mode": swing_horizontal_mode,
        }

        await self.hass_services_async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_SWING_HORIZONTAL_MODE,
            data,
        )

    async def set_temperature(self, temperature, max_temp, min_temp, command_cause: str | None = None, blocking: bool = False):
        """Set the target temperature. A pending hvac_mode is sent in the same service call."""
        operation = command_context(self, command_cause)
        if not self.is_initialized:
            await async_report_climate_command(self, UnderlyingCommandKind.TARGET_TEMPERATURE, temperature, UnderlyingCommandOutcome.BLOCKED, operation)
            return

        # Climate devices in fan_only or dry mode must not receive set_temperature commands
        # because some integrations reject them with an error.
        if self._hvac_mode in (VThermHvacMode_FAN_ONLY, VThermHvacMode_DRY):
            _LOGGER.debug("%s - Don't send target temperature because underlying hvac_mode is %s", self, self._hvac_mode)
            await async_report_climate_command(self, UnderlyingCommandKind.TARGET_TEMPERATURE, temperature, UnderlyingCommandOutcome.BLOCKED, operation)
            return False

        # Issue 508 we have to take care of service set_temperature or set_range
        target_temp = self.clamp_sent_value(temperature)
        # A pending mode can only leave with a set_temperature: it must not be skipped with an echoed setpoint
        if operation is not None and operation.demand_id is not None and not operation.is_deferred and not self._mode_not_sent and self.underlying_target_temperature == target_temp:
            self._last_sent_temperature = target_temp
            await async_report_climate_command(self, UnderlyingCommandKind.TARGET_TEMPERATURE, target_temp, UnderlyingCommandOutcome.ALREADY_IN_PLACE, operation)
            return False
        data = {
            ATTR_ENTITY_ID: self._entity_id,
        }

        _LOGGER.info("%s - Set setpoint temperature to: %s", self, target_temp)

        # Issue 807 add TARGET_TEMPERATURE only if in the features.
        # Use a bitwise test (not the `in` operator): self.supported_features is read
        # from the underlying entity's state attributes, where Home Assistant may store
        # it as a plain int (e.g. for restored states). `EnumMember in <int>` raises
        # `TypeError: argument of type 'int' is not a container or iterable`, whereas
        # the bitwise `&` works for both a plain int and a ClimateEntityFeature IntFlag.
        # This matches the bitwise pattern already used elsewhere in this class
        # (fan_modes / swing_modes).
        if self.supported_features & ClimateEntityFeature.TARGET_TEMPERATURE_RANGE:
            data.update(
                {
                    ATTR_TARGET_TEMP_HIGH: target_temp,
                    ATTR_TARGET_TEMP_LOW: target_temp,
                }
            )

        if self.supported_features & ClimateEntityFeature.TARGET_TEMPERATURE:
            data[ATTR_TEMPERATURE] = target_temp

        if self.is_command_blocked(CLIMATE_DOMAIN, SERVICE_SET_TEMPERATURE):
            await async_report_climate_command(self, UnderlyingCommandKind.TARGET_TEMPERATURE, target_temp, UnderlyingCommandOutcome.BLOCKED, operation)
            return False

        # Deliver the pending mode in the same call. Without a temperature key the call cannot carry it
        # (no supported temperature feature), so the pending mode stays for the repair.
        if self._mode_not_sent and ATTR_TEMPERATURE in data:
            data["hvac_mode"] = to_legacy_ha_hvac_mode(self._hvac_mode)
            self._mode_not_sent = False
            # The mode is reported under the operation that decided it when the setpoint itself has none
            if operation is None:
                operation = self._mode_operation
            self._mode_operation = None

        self._last_sent_temperature = target_temp
        await async_send_climate_command(self, SERVICE_SET_TEMPERATURE, data, operation, blocking=blocking)

        _LOGGER.debug("%s - Last_sent_temperature is now: %s", self, self._last_sent_temperature)

        return True

    @property
    def last_sent_temperature(self) -> float | None:
        """Get the last send temperature. None if no temperature have been sent yet"""
        return self._last_sent_temperature

    @property
    def is_mode_pending(self) -> bool:
        """True when a heat/cool decided by VTherm is not sent yet and waits for the next set_temperature"""
        return self._mode_not_sent

    def mark_temperature_as_sent(self, temperature: float):
        self._last_sent_temperature = temperature

    @property
    def last_off_sent_at(self) -> datetime | None:
        """Last time OFF was sent to this underlying, None if never"""
        return self._last_off_sent_datetime

    @property
    def commanded_hvac_mode(self) -> VThermHvacMode | None:
        """The HVAC mode last applied by the core to this underlying"""
        return self._hvac_mode

    @property
    def hvac_action(self) -> HVACAction | None:
        """Get the hvac action of the underlying"""
        if not self.is_initialized:
            return None

        hvac_mode = self.hvac_mode
        if hvac_mode is None or str(hvac_mode) in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        if hvac_mode == VThermHvacMode_OFF:
            return HVACAction.OFF

        hvac_action = self.underlying_hvac_action
        if hvac_action is None:
            # simulate hvac action if not provided by underlying climate
            underlying_target = self.underlying_target_temperature
            underlying_current = self.underlying_current_temperature

            if underlying_target is not None and underlying_current is not None:
                # Both values come from the underlying device — use them as a consistent pair
                target = underlying_target
                current = underlying_current
            else:
                # Fall back entirely to VTherm-managed temperatures (room sensor)
                # This prevents mixing device-internal and room sensor temperatures
                target = self._thermostat.target_temperature
                current = self._thermostat.current_temperature

            if not isinstance(target, (int, float)) or not math.isfinite(target) or not isinstance(current, (int, float)) or not math.isfinite(current):
                return None

            _LOGGER.debug(
                "%s - hvac_action simulation target=%s, current=%s, hvac_mode=%s",
                self,
                target,
                current,
                hvac_mode,
            )
            dtemp = target - current

            if hvac_mode == VThermHvacMode_COOL:
                hvac_action = HVACAction.COOLING if dtemp < 0 else HVACAction.IDLE
            elif hvac_mode in (VThermHvacMode_HEAT, VThermHvacMode_HEAT_COOL):
                hvac_action = HVACAction.HEATING if dtemp > 0 else HVACAction.IDLE
            else:
                return None

        return normalize_hvac_action(hvac_action)

    @property
    def hvac_mode(self) -> VThermHvacMode | None:
        """Get the hvac mode of the underlying"""
        if not self.is_initialized:
            return None
        state = self._state_manager.get_state(self._entity_id)
        return state.state if state is not None else None

    @property
    def fan_mode(self) -> str | None:
        """Get the fan_mode of the underlying"""
        if not self.is_initialized or self.supported_features & ClimateEntityFeature.FAN_MODE == 0:
            return None
        return self.get_underlying_attribute(ATTR_FAN_MODE)

    @property
    def swing_mode(self) -> str | None:
        """Get the swing_mode of the underlying"""
        if not self.is_initialized or self.supported_features & ClimateEntityFeature.SWING_MODE == 0:
            return None
        return self.get_underlying_attribute(ATTR_SWING_MODE)

    @property
    def swing_horizontal_mode(self) -> str | None:
        """Get the swing_horizontal_mode of the underlying"""
        return self.get_underlying_attribute(ATTR_SWING_HORIZONTAL_MODE)

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Get the supported features of the climate"""
        return self.get_underlying_attribute(ATTR_SUPPORTED_FEATURES) or ClimateEntityFeature(0)

    @property
    def hvac_modes(self) -> list[VThermHvacMode]:
        """Get the hvac_modes"""
        if not self.is_initialized:
            return []
        return self.get_underlying_attribute(ATTR_HVAC_MODES)

    @property
    def current_humidity(self) -> float | None:
        """Get the humidity"""
        return self.get_underlying_attribute(ATTR_CURRENT_HUMIDITY)

    @property
    def fan_modes(self) -> list[str]:
        """Get the fan_modes"""
        if not self.is_initialized or self.supported_features & ClimateEntityFeature.FAN_MODE == 0:
            return []
        return self.get_underlying_attribute(ATTR_FAN_MODES)

    @property
    def swing_modes(self) -> list[str]:
        """Get the swing_modes"""
        if not self.is_initialized or self.supported_features & ClimateEntityFeature.SWING_MODE == 0:
            return []
        return self.get_underlying_attribute(ATTR_SWING_MODES)

    @property
    def swing_horizontal_modes(self) -> list[str]:
        """Get the swing_horizontal_modes"""
        if not self.is_initialized or self.supported_features & ClimateEntityFeature.SWING_HORIZONTAL_MODE == 0:
            return []
        return self.get_underlying_attribute(ATTR_SWING_HORIZONTAL_MODES)

    @property
    def temperature_unit(self) -> str:
        """Get the temperature_unit"""
        return self.get_underlying_attribute("temperature_unit") or UnitOfTemperature.CELSIUS

    @property
    def min_temp(self) -> float | None:
        """Get the min_temp"""
        return self.get_underlying_attribute(ATTR_MIN_TEMP)

    @property
    def max_temp(self) -> float | None:
        """Get the max_temp"""
        return self.get_underlying_attribute(ATTR_MAX_TEMP)

    @property
    def target_temperature_step(self) -> float | None:
        """Get the target_temperature_step"""
        return self.get_underlying_attribute(ATTR_TARGET_TEMP_STEP)

    @property
    def target_temperature_high(self) -> float | None:
        """Get the target_temperature_high"""
        # Not implemented in VTherm, always returns None
        return None

    @property
    def target_temperature_low(self) -> float | None:
        """Get the target_temperature_low"""
        # Not implemented in VTherm, always returns None
        return None

    @property
    def underlying_target_temperature(self) -> float:
        """Get the target_temperature"""
        value = self.get_underlying_attribute("target_temperature")
        if value is not None:
            return value
        return self.get_underlying_attribute(ATTR_TEMPERATURE)

    def is_setpoint_reported(self, value: float) -> bool:
        """True when the underlying reports `value` as its setpoint, on every value `set_temperature` sends:
        both bounds for a range device, the target temperature for the others. A missing value counts as different."""
        features = self.supported_features
        reported = []
        if features & ClimateEntityFeature.TARGET_TEMPERATURE_RANGE:
            reported += [self.get_underlying_attribute(ATTR_TARGET_TEMP_LOW), self.get_underlying_attribute(ATTR_TARGET_TEMP_HIGH)]
        if features & ClimateEntityFeature.TARGET_TEMPERATURE or not features & ClimateEntityFeature.TARGET_TEMPERATURE_RANGE:
            reported.append(self.underlying_target_temperature)
        return all(isinstance(item, (int, float)) and round(item, 6) == round(value, 6) for item in reported)

    @property
    def underlying_current_temperature(self) -> float | None:
        """Get the underlying current_temperature if it exists
        and if initialized"""
        return self.get_underlying_attribute(ATTR_CURRENT_TEMPERATURE)

    @property
    def underlying_hvac_action(self) -> HVACAction | None:
        """Get the underlying hvac_action if it exists
        and if initialized"""
        return self.get_underlying_attribute(ATTR_HVAC_ACTION)

    @property
    def is_aux_heat(self) -> bool:
        """Get the is_aux_heat"""
        return self.get_underlying_attribute("is_aux_heat")

    def get_underlying_attribute(self, attribute_name: str) -> Any:
        """Get an attribute from the underlying climate"""
        if not self.is_initialized:
            return None
        state = self._state_manager.get_state(self._entity_id)
        if state is None:
            return None
        return state.attributes.get(attribute_name, None)

    @overrides
    def clamp_sent_value(self, value) -> float:
        """Adapt the target temperature to the device's setpoint step and bounds."""
        if not self.is_initialized:
            raise RuntimeError(f"{self} - cannot cap sent value because underlying is not initialized")
            # return value

        # Gets the min_temp and max_temp.
        # Values from state attributes are already in HA's configured unit (same as value),
        # because HA's climate component normalizes them via show_temp() before storing.
        # No unit conversion is needed here.

        min_val = self.min_temp
        max_val = self.max_temp
        new_value = self.adapt_to_device_step(value)

        if min_val is not None:
            new_value = max(min_val, new_value)
        if max_val is not None:
            max_step_value = self.adapt_to_device_step(max_val)
            step = self.target_temperature_step
            if max_step_value > max_val and step is not None:
                max_step_value = round(max_step_value - step, 6)
            new_value = min(new_value, max_step_value)

        if new_value != value:
            _LOGGER.info(
                "%s - Target temperature adapted to device constraints. new_value=%s value=%s min=%s max=%s",
                self,
                new_value,
                value,
                min_val,
                max_val,
            )

        return new_value

    def adapt_to_device_step(self, value: float) -> float:
        """Round to the device's step relative to its minimum temperature, if known."""
        step = self.target_temperature_step
        if step is None or not math.isfinite(step) or step <= 0:
            return value
        base = self.min_temp or 0.0
        return round(base + round_to_nearest(value - base, step), 6)

    def set_min_max_step_sync_entity(
        self,
        min_sync_entity: float,
        max_sync_entity: float,
        step_sync_entity: float,
    ):
        """Set the min, max and step for the offset calibration synchronization"""
        self._min_sync_entity = min_sync_entity
        self._max_sync_entity = max_sync_entity
        self._step_sync_entity = step_sync_entity

    async def check_and_repair(self) -> bool:
        """Check if the underlying device state matches the desired state and repair if needed.
        Returns True if a repair was performed."""
        hvac_mode = self._thermostat.vtherm_hvac_mode
        # The mode really expected on the underlying (e.g. SLEEP -> HEAT/COOL for valve regulation)
        expected_hvac_mode = self._thermostat.get_underlying_hvac_mode(hvac_mode) if hvac_mode is not None else None

        under_hvac_mode = self.hvac_mode

        _LOGGER.debug("%s - Checking if underlying climate state needs repair. hvac_mode=%s, expected_hvac_mode=%s, under_hvac_mode=%s", self, hvac_mode, expected_hvac_mode, under_hvac_mode)

        if hvac_mode is None or under_hvac_mode is None:
            return False

        if str(expected_hvac_mode) == str(under_hvac_mode):
            return False

        # Only count a repair if something has really been sent
        return await self.set_hvac_mode(hvac_mode)

    @property
    def min_sync_entity(self) -> float:
        """Get the min sync entity"""
        return self._min_sync_entity

    @property
    def max_sync_entity(self) -> float:
        """Get the max sync entity"""
        return self._max_sync_entity

    @property
    def step_sync_entity(self) -> float:
        """Get the step sync entity"""
        return self._step_sync_entity

# ----------------------------------------------------------------
# UnderlyingValve
# ----------------------------------------------------------------
class UnderlyingValve(UnderlyingEntity):
    """Represent a underlying switch"""

    # Time to wait after a command before a repair. None: resend_delay_sec. A plugin may ask for more.
    _repair_wait_sec: float | None = None

    def __init__(
        self,
        hass: HomeAssistant,
        thermostat: Any,
        valve_entity_id: str,
        entity_type: UnderlyingEntityType = UnderlyingEntityType.VALVE,
        min_opening_degree: int | None = None,
        max_opening_degree: int | None = None,
        max_closing_degree: int = 100,
        opening_threshold: int = 0,
        has_valve_control: bool = False,
    ) -> None:
        """Initialize the underlying valve"""

        super().__init__(
            hass=hass,
            thermostat=thermostat,
            entity_type=entity_type,
            entity_id=valve_entity_id,
        )
        self._hvac_mode = None
        self._percent_open: int | None = None  # self._thermostat.valve_open_percent
        self._raw_percent_open: float | None = None
        self._min_open: float | None = None
        self._max_open: float | None = None
        self._last_sent_temperature = None
        self._last_sent_opening_value: int | None = None
        self._min_opening_degree = min_opening_degree
        self._max_opening_degree = max_opening_degree
        self._max_closing_degree = max_closing_degree
        self._opening_threshold = opening_threshold
        self._has_valve_control = has_valve_control

    def init_valve_state_min_max_open(self):
        """Initialize the min and max open percent"""
        if not self.is_initialized:
            raise RuntimeError(f"{self} - cannot init min/max open because underlying is not initialized")

        valve_state = self._state_manager.get_state(self.entity_id)
        valve_open: float = get_safe_float_value(valve_state.state)
        if valve_open is None:
            # should not happen
            raise ValueError(f"{self} - cannot check_initial_state because underlying entity {self._entity_id} value {valve_state.state} is not a valid float")

        self._last_sent_opening_value = valve_open

        if "min" in valve_state.attributes and "max" in valve_state.attributes:
            self._min_open = valve_state.attributes["min"]
            self._max_open = valve_state.attributes["max"]
        else:
            self._min_open = 0
            self._max_open = 100

    @overrides
    async def check_initial_state(self) -> None:
        """Reconcile the reported opening with the first known demand."""
        self.init_valve_state_min_max_open()
        raw_percent = self._thermostat.valve_demand_percent
        if raw_percent is not None and (self._has_valve_control or self._percent_open is None):
            self._raw_percent_open = raw_percent
            self._percent_open = self._get_controlled_percent(raw_percent)

        is_device_active = self.is_device_active
        if raw_percent is None or (is_device_active and self.should_device_be_active):
            # Compare the first scheduled command with the measured opening, already on the device scale.
            self._percent_open = self._last_sent_opening_value
            return

        if self.should_device_be_active:
            _LOGGER.info(
                "%s - The valve should be active (percent_open=%.0f), but the underlying valve is closed (current_valve_opening=%.0f). Opening valve %s",
                self,
                self._percent_open or 9999,
                self._last_sent_opening_value or 9999,
                self._entity_id,
            )
            await self.send_percent_open(cause=ValveCommandCause.STARTUP)
        elif is_device_active:
            _LOGGER.info(
                "%s - The valve should not be active (percent_open=%.0f), but the underlying valve is open (current_valve_opening=%.0f). Closing valve %s",
                self,
                self._percent_open or 9999,
                self._last_sent_opening_value or 9999,
                self._entity_id,
            )
            self._percent_open = self._get_controlled_percent(0)
            self._raw_percent_open = 0
            await self.send_percent_open(cause=ValveCommandCause.STARTUP)

    async def send_percent_open(self, fixed_value: int = None, cause: ValveCommandCause = ValveCommandCause.REGULATION):  # pylint: disable=unused-argument
        """Send the percent open to the underlying valve. The cause is only used by valve-regulation underlyings"""
        # This may fails if called after shutdown
        value = self._percent_open if fixed_value is None else fixed_value
        await self.send_value_to_number(self._entity_id, value)
        self._last_sent_opening_value = value

    async def turn_off(self):
        """Turn heater toggleable device off."""
        _LOGGER.debug("%s - Stopping underlying valve entity %s", self, self._entity_id)
        # Issue 341
        is_active = self.is_device_active
        self._percent_open = self._get_controlled_percent(0)
        self._raw_percent_open = 0
        if is_active:
            await self.send_percent_open(cause=ValveCommandCause.TURN_OFF)

    async def turn_on(self):
        """Nothing to do for Valve because it cannot be turned on"""
        await self.set_valve_open_percent()

    @overrides
    async def async_inhibition_stop(self):
        """Close the valve, even if it reports it is already closed"""
        self._percent_open = self._get_controlled_percent(0)
        self._raw_percent_open = 0
        await self.send_percent_open(cause=ValveCommandCause.TURN_OFF)

    @overrides
    async def async_inhibition_resync(self):
        """Follow the real opening (in the controlled scale, the one sent to the valve)"""
        current = self.current_valve_opening
        self._last_sent_opening_value = current
        self._percent_open = round(current) if current is not None else None

    async def set_hvac_mode(self, hvac_mode: VThermHvacMode, command_cause: str | None = None) -> bool:
        """Set the HVACmode. Returns true if something have change"""

        if hvac_mode == VThermHvacMode_OFF:
            self._raw_percent_open = 0
            if self.is_device_active:
                await self.turn_off()
            elif self.is_initialized:
                self._percent_open = self._get_controlled_percent(0)

        if hvac_mode != VThermHvacMode_OFF and not self.is_device_active:
            await self.turn_on()

        if self._hvac_mode != hvac_mode:
            self._hvac_mode = hvac_mode
            return True
        else:
            return False

    @property
    def should_device_be_active(self) -> bool:
        """If the toggleable device is currently active."""
        if not self._has_valve_control:
            return self._percent_open > (self._min_open or 0) if isinstance(self._percent_open, (int, float)) else False

        return (
            self._raw_percent_open > 0 and self._raw_percent_open >= self._opening_threshold
            if isinstance(self._raw_percent_open, (int, float))
            else False
        )

    @property
    def is_device_active(self) -> bool | None:
        """If the toggleable device is currently active."""
        if (current_opening := self.current_valve_opening) is None:
            return None

        return current_opening > max(100 - self._max_closing_degree, self._min_open or 0)

    @overrides
    def clamp_sent_value(self, value) -> float:
        """Try to adapt the open_percent value to the min / max found
        in the underlying entity (if any)"""
        if not self.is_initialized:
            raise RuntimeError(f"{self} - cannot clamp sent value because underlying is not initialized")
            # return value

        # Gets the last number state
        new_value = round(max(self._min_open, min(value / 100 * self._max_open, self._max_open)))

        if new_value != value:
            _LOGGER.info(
                "%s - Valve open percent have been updated due min, max of the underlying entity. new_value=%.0f value=%.0f min=%.0f max=%.0f",
                self,
                new_value,
                value,
                self._min_open,
                self._max_open,
            )

        return new_value

    async def set_valve_open_percent(self):
        """Update the valve open percent"""
        raw_percent = self._thermostat.valve_open_percent
        self._raw_percent_open = raw_percent
        caped_val = self._get_controlled_percent(raw_percent)
        if self._percent_open == caped_val:
            # No changes
            return

        self._percent_open = caped_val
        # Send the new command to valve via a service call

        _LOGGER.info(
            "%s - Setting valve ouverture percent to %s", self, self._percent_open
        )
        # Send the change to the valve, in background
        # self._hass.create_task(self.send_percent_open())
        await self.send_percent_open()

    def _get_controlled_percent(self, raw_percent: int) -> int:
        """Convert the raw TPI command to the effective valve command."""
        if self._min_opening_degree is None or self._max_opening_degree is None:
            return self.clamp_sent_value(raw_percent)

        opening_degree, _ = OpeningClosingDegreeCalculation.calculate_opening_closing_degree(
            brut_valve_open_percent=raw_percent,
            min_opening_degree=self._min_opening_degree,
            max_closing_degree=self._max_closing_degree,
            max_opening_degree=self._max_opening_degree,
            opening_threshold=self._opening_threshold,
        )
        if not self.is_initialized:
            raise RuntimeError(f"{self} - cannot clamp sent value because underlying is not initialized")

        return round(max(self._min_open, min(opening_degree, self._max_open)))

    def remove_entity(self):
        """Remove the entity"""
        super().remove_entity()

    @property
    def percent_open(self) -> int:
        """The current percent open"""
        return self._percent_open

    @property
    def last_sent_opening_value(self) -> int | None:
        """Return the last sent value to the valve"""
        return self._last_sent_opening_value

    @property
    def command_percent(self) -> int | None:
        """Return the effective command sent to the valve."""
        return self._percent_open

    @overrides
    async def check_and_repair(self) -> bool:
        """Check if the valve opening matches the expected value and repair if needed.
        Returns True if a repair was performed."""
        if self._hvac_mode == VThermHvacMode_OFF and not self.is_device_active:
            return False

        expected_opening = self._percent_open if self._hvac_mode == VThermHvacMode_OFF else self._last_sent_opening_value
        current = self.current_valve_opening

        if expected_opening is None or current is None:
            return False

        _LOGGER.debug("%s - Checking if underlying valve state needs repair. expected=%s, current=%s", self, expected_opening, current)

        if abs(current - expected_opening) <= 0.5:
            return False

        # Only a plugin can ask for a wait here.
        # Without a plugin, the grace period is applied by the repair manager, not by a direct check.
        if self._repair_wait_sec is not None and self._thermostat.now < self._last_command_sent_datetime + timedelta(seconds=self._repair_wait_sec):
            _LOGGER.debug(
                "%s - Skipping valve state repair while waiting for the last command to be applied",
                self,
            )
            return False

        await self.send_percent_open(cause=ValveCommandCause.REPAIR)
        return True

    @property
    def current_valve_opening(self) -> float | None:
        """Get the current valve opening from the underlying entity"""

        if (valve_state := self._state_manager.get_state(self.entity_id)) is None:
            return None
        valve_open: float = get_safe_float_value(valve_state.state)
        return valve_open

# ----------------------------------------------------------------
# UnderlyingValveRegulation
# ----------------------------------------------------------------
class UnderlyingValveRegulation(UnderlyingValve):
    """A specific underlying class for Valve regulation"""

    def __init__(
        self,
        hass: HomeAssistant,
        thermostat: Any,
        opening_degree_entity_id: str,
        closing_degree_entity_id: str,
        climate_underlying: UnderlyingClimate,
        min_opening_degree: int = 0,
        max_opening_degree: int = 100,
        max_closing_degree: int = 100,
        opening_threshold: int = 0,
    ) -> None:
        """Initialize the underlying TRV with valve regulation"""
        super().__init__(
            hass,
            thermostat,
            opening_degree_entity_id,
            entity_type=UnderlyingEntityType.VALVE_REGULATION,
        )
        self._opening_degree_entity_id: str = opening_degree_entity_id
        self._closing_degree_entity_id: str = closing_degree_entity_id
        self._has_max_closing_degree: bool = closing_degree_entity_id is not None
        self._climate_underlying = climate_underlying
        self._max_opening_degree: float = max_opening_degree
        self._min_opening_degree: int = min_opening_degree
        self._max_closing_degree: int = max_closing_degree
        self._opening_threshold: int = opening_threshold
        self._seed_attempted_targets: set[str] = set()
        self._seed_diagnostics: dict[str, str] = {}
        # What the last command was: the degree computed by the core, the one finally sent, and whether a plugin wrote the valve
        self._last_core_opening: int | None = None
        self._last_final_opening: int | None = None
        self._last_write_handled: bool = False

        if self._min_opening_degree >= self._max_opening_degree:
            self._min_opening_degree = self._opening_threshold
            _LOGGER.error(
                f"min_opening_degree must be less than the max value of the opening degree of the entity {self._opening_degree_entity_id}. Value has been defaulted to opening threshold ({self._opening_threshold})"
            )

    @overrides
    async def check_initial_state(self):
        """Handle initial valve state change and hvac_mode"""

        _LOGGER.debug("%s - Starting initial state check for valve regulation underlying", self)

        # Initialize valve state and min max opening
        self.init_valve_state_min_max_open()

        if self._thermostat.is_sleeping:
            self._percent_open = 100
            await self.send_percent_open(cause=ValveCommandCause.STARTUP)
            return

        hvac_mode = self._thermostat.vtherm_hvac_mode
        device_valve_opening = self.current_valve_opening  # the real opening value

        # cuurent_hvac_mode_is_active = self._state_manager.get_state(self._climate_underlying.entity_id).state not in [HVACMode.OFF, STATE_UNAVAILABLE, STATE_UNKNOWN]

        should_be_on = hvac_mode != VThermHvacMode_OFF and not self._thermostat.is_sleeping
        # is_on = cuurent_hvac_mode_is_active or (device_valve_opening is not None and device_valve_opening > self._opening_threshold)
        is_on = device_valve_opening is not None and device_valve_opening > self._opening_threshold

        if should_be_on and not is_on:
            _LOGGER.debug(
                "%s - The valve should be active (hvac_mode=%s, sleeping=%s, percent_open=%.0f), but the underlying device is off or below threshold (current_valve_opening=%.0f). Opening valve %s",
                self,
                hvac_mode,
                self._thermostat.is_sleeping,
                self._percent_open or 9999,
                device_valve_opening or 9999,
                self._entity_id,
            )
            # await self._climate_underlying.set_hvac_mode(hvac_mode)
            if self._thermostat.is_sleeping:
                self._percent_open = 100
                _LOGGER.debug("%s - is sleeping, setting percent_open to 100", self)
                await self.send_percent_open(cause=ValveCommandCause.STARTUP)
            else:
                calculated_percent = self._thermostat.valve_open_percent
                if calculated_percent is not None and calculated_percent > 0:
                    # TPI says heating is needed — respect the calculated value
                    self._percent_open = calculated_percent
                    _LOGGER.debug("%s - TPI says %.0f%% heating needed — opening valve", self, calculated_percent)
                    await self.send_percent_open(cause=ValveCommandCause.STARTUP)
                else:
                    # TPI says 0% (no heating needed) — do not open the valve here.
                    # The normal startup flow will send the correct 0% command separately.
                    _LOGGER.debug(
                        "%s - Should be on (hvac_mode=%s) but TPI says 0%% or not yet calculated — leaving valve closed to avoid race condition",
                        self,
                        hvac_mode,
                    )

        elif not should_be_on and is_on:
            _LOGGER.debug(
                "%s - The hvac mode is OFF and not sleeping, but the underlying device is not at off. Setting to %d%% device %s",
                self,
                self._opening_threshold,
                self._entity_id,
            )
            self._percent_open = self._opening_threshold
            _LOGGER.debug("%s - off and not sleeping, setting percent_open to %d", self, self._percent_open)
            await self.send_percent_open(cause=ValveCommandCause.STARTUP)
            # await self._climate_underlying.set_hvac_mode(hvac_mode)

    def startup(self):
        """Startup the Entity. Listen to the underlying state changes"""

        # Register the valve listener
        # super().startup()

        # starts listening and can provide the initial cached state.
        # TODO peut être que écouter self._opening_degree_entity_id ne sert à rien ici puisque c'est super() qui le fait
        entities = [self._opening_degree_entity_id]
        if self._has_max_closing_degree:
            entities.append(self._closing_degree_entity_id)
        self._state_manager.add_underlying_entities(entities)

    async def async_startup(self) -> None:
        """Install normal listeners then run the bounded one-shot seed."""
        self.startup()
        await self._seed_unknown_degrees_once()

    @staticmethod
    def _is_finite_number(value: Any) -> bool:
        """Return whether a value is a finite numeric value, excluding bool."""
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    def _target_state_kind(self, entity_id: str) -> str:
        """Classify a configured degree state for the one-shot seed."""
        state = self._state_manager.get_state(entity_id)
        if state is None:
            return "state_absent"
        if state.state == STATE_UNKNOWN:
            return "unknown"
        if state.state == STATE_UNAVAILABLE:
            return "state_unavailable"
        value = get_safe_float_value(state.state)
        return "numeric" if value is not None and math.isfinite(value) else "invalid_target_state"

    def _seed_pair_if_valid(self, targets: list[str]) -> tuple[int, int] | None:
        """Return the safe d=0 pair only when all pair preconditions hold."""
        configured_bounds = (
            self._min_opening_degree,
            self._max_opening_degree,
            self._max_closing_degree,
            self._opening_threshold,
        )
        if not all(self._is_finite_number(value) for value in configured_bounds):
            return None
        if not (0 <= self._min_opening_degree < self._max_opening_degree <= 100 and 0 <= self._max_closing_degree <= 100 and 0 <= self._opening_threshold <= 100):
            return None

        opening_degree, closing_degree = OpeningClosingDegreeCalculation.calculate_opening_closing_degree(
            brut_valve_open_percent=0,
            min_opening_degree=self._min_opening_degree,
            max_closing_degree=self._max_closing_degree,
            max_opening_degree=self._max_opening_degree,
            opening_threshold=self._opening_threshold,
        )
        if not all(isinstance(value, int) and not isinstance(value, bool) for value in (opening_degree, closing_degree)):
            return None

        values = {
            self._opening_degree_entity_id: opening_degree,
            self._closing_degree_entity_id: closing_degree,
        }
        for entity_id in targets:
            state = self._state_manager.get_state(entity_id)
            if state is None:
                return None
            minimum = state.attributes.get("min")
            maximum = state.attributes.get("max")
            if not self._is_finite_number(minimum) or not self._is_finite_number(maximum):
                return None
            minimum_value = float(minimum)
            maximum_value = float(maximum)
            if minimum_value > maximum_value:
                return None
            if not minimum_value <= values[entity_id] <= maximum_value:
                return None

        return opening_degree, closing_degree

    async def _seed_unknown_degrees_once(self) -> None:
        """Seed exact unknown degree targets once without affecting readiness."""
        targets = self.valve_entity_ids
        state_kinds = {entity_id: self._target_state_kind(entity_id) for entity_id in targets}
        invalid_targets = {entity_id: kind for entity_id, kind in state_kinds.items() if kind not in ("numeric", "unknown")}
        if invalid_targets:
            self._seed_diagnostics.update(invalid_targets)
            _LOGGER.warning("%s - Valve-regulation seed skipped: %s", self, invalid_targets)
            return

        unknown_targets = [entity_id for entity_id, kind in state_kinds.items() if kind == "unknown"]
        if not unknown_targets:
            for entity_id in targets:
                self._seed_diagnostics[entity_id] = "already_numeric"
            return

        pair = self._seed_pair_if_valid(targets)
        if pair is None:
            for entity_id in targets:
                self._seed_diagnostics[entity_id] = "invalid_bounds"
            _LOGGER.warning("%s - Valve-regulation seed skipped: invalid_bounds", self)
            return

        values = dict(zip((self._opening_degree_entity_id, self._closing_degree_entity_id), pair))
        for entity_id in unknown_targets:
            if entity_id in self._seed_attempted_targets:
                continue
            self._seed_attempted_targets.add(entity_id)
            try:
                await self.send_value_to_number(entity_id, values[entity_id])
            except Exception:  # pragma: no cover - helper errors are integration-dependent
                self._seed_diagnostics[entity_id] = "service_error"
                _LOGGER.warning("%s - Valve-regulation seed service_error for %s", self, entity_id)
            else:
                self._seed_diagnostics[entity_id] = "seed_attempted"
                _LOGGER.info("%s - Valve-regulation seed_attempted for %s with value %s", self, entity_id, values[entity_id])

    @overrides
    async def async_inhibition_exit_seed(self):
        """Run the bootstrap seed again (#2049): it was dropped by the gate if the VTherm
        started inhibited, and an unknown degree may be what keeps the VTherm not ready"""
        self._seed_attempted_targets.clear()
        await self._seed_unknown_degrees_once()

    @overrides
    async def async_inhibition_resync(self):
        """_percent_open is a raw percentage here: keep it only if the real degrees still
        match it, else force a resend"""
        current = self.current_valve_opening
        self._last_sent_opening_value = current
        if isinstance(self._percent_open, (int, float)):
            opening_degree, closing_degree = OpeningClosingDegreeCalculation.calculate_opening_closing_degree(
                brut_valve_open_percent=self._percent_open,
                min_opening_degree=self._min_opening_degree,
                max_closing_degree=self._max_closing_degree,
                max_opening_degree=self._max_opening_degree,
                opening_threshold=self._opening_threshold,
            )
            # A plugin may have changed the degree the core computed for this percent: the final value is the expected one
            check_closing = True
            if self._last_final_opening is not None and self._last_core_opening == opening_degree:
                if self._last_final_opening != opening_degree:
                    opening_degree = self._last_final_opening
                    closing_degree = 100 - opening_degree
                # a plugin which wrote the valve itself is also responsible for the closing degree
                check_closing = not self._last_write_handled
            closing_state = self._state_manager.get_state(self._closing_degree_entity_id) if self.has_closing_degree_entity else None
            if current != opening_degree or (check_closing and self.has_closing_degree_entity and get_safe_float_value(closing_state.state if closing_state else None) != closing_degree):
                self._percent_open = None

    @property
    def bootstrap_diagnostics(self) -> dict[str, Any]:
        """Return seed diagnostics without inferring target readiness."""
        return {
            "seed_targets": dict(self._seed_diagnostics),
            "seed_attempted_targets": sorted(self._seed_attempted_targets),
        }

    @overrides
    def remove_entity(self):
        """Remove the listener without issuing a compensating command."""
        super().remove_entity()

    @overrides
    def _get_controlled_percent(self, raw_percent: int) -> int:
        """Keep the raw TPI percentage until ``send_percent_open``.

        ``send_percent_open`` below already applies the opening/closing-degree
        calculation. The base implementation performs the same calculation for
        direct ``over_valve`` control, which would otherwise transform the
        value twice for valve-regulation underlyings.
        """
        return raw_percent

    async def send_percent_open(self, fixed_value: int = None, cause: ValveCommandCause = ValveCommandCause.REGULATION):
        """Send the percent open to the underlying valve"""
        # Caclulate percent_open
        value = self._percent_open if fixed_value is None else fixed_value
        opening_degree, closing_degree = OpeningClosingDegreeCalculation.calculate_opening_closing_degree(
            brut_valve_open_percent=value,
            min_opening_degree=self._min_opening_degree,
            max_closing_degree=self._max_closing_degree,
            max_opening_degree=self._max_opening_degree,
            opening_threshold=self._opening_threshold,
        )
        requested_opening_degree = opening_degree
        handled = False
        settle_sec: float | None = None

        # A plugin may change the opening degree, or write the valve itself. Nothing is asked when the gate blocks the write.
        if not self._is_write_blocked():
            opening_degree, handled, settle_sec = await self._thermostat.external_manager.async_before_valve_write(
                ValveWriteRequest(
                    climate_entity_id=self._climate_underlying.entity_id,
                    opening_degree_entity_id=self._opening_degree_entity_id,
                    closing_degree_entity_id=self._closing_degree_entity_id if self.has_closing_degree_entity else None,
                    percent_open=int(value or 0),
                    opening_degree=opening_degree,
                    requested_opening_degree=requested_opening_degree,
                    max_opening_degree=self._max_opening_degree,
                    hvac_mode=str(self._thermostat.vtherm_hvac_mode),
                    cause=cause,
                )
            )
            if opening_degree != requested_opening_degree:
                closing_degree = 100 - opening_degree

            self._last_core_opening = requested_opening_degree
            self._last_final_opening = opening_degree
            self._last_write_handled = handled
        else:
            self._last_core_opening = None
            self._last_final_opening = None
            self._last_write_handled = False

        if handled:
            # The plugin writes the valve: the core only remembers the value the valve will end at
            self._last_sent_opening_value = opening_degree
        else:
            # Send opening_degree in UnderlyingValve
            await super().send_percent_open(opening_degree)

            if self.has_closing_degree_entity:
                await self.send_value_to_number(self._closing_degree_entity_id, closing_degree)

        # The repair waits for the end of the command, as a plugin announced it
        if handled or settle_sec is not None:
            self._repair_wait_sec = settle_sec if settle_sec is not None else resend_delay_sec
            self._last_command_sent_datetime = self._thermostat.now
        else:
            self._repair_wait_sec = None

        _LOGGER.debug(
            "%s - valve regulation - I have sent opening_degree=%s closing_degree=%s (handled by a plugin: %s)",
            self,
            opening_degree,
            closing_degree,
            handled,
        )

        await self._notify_valve_command(
            value,
            opening_degree,
            closing_degree if self.has_closing_degree_entity else None,
            cause,
            requested_opening_degree=requested_opening_degree if opening_degree != requested_opening_degree else None,
            written_by_plugin=handled,
        )

    def _is_write_blocked(self) -> bool:
        """True when the inhibition gate drops the commands to the opening degree entity"""
        return self.is_command_blocked(self._opening_degree_entity_id.split(".")[0], SERVICE_SET_VALUE)

    async def _notify_valve_command(
        self,
        percent_open: int,
        opening_degree: int,
        closing_degree: int | None,
        cause: ValveCommandCause,
        requested_opening_degree: int | None = None,
        written_by_plugin: bool = False,
    ) -> None:
        """Issue #2181 - notify external managers that a valve command was sent"""
        # The inhibition gate drops the number.set_value commands: nothing was sent, nothing to notify
        if self._is_write_blocked():
            _LOGGER.debug("%s - after-valve-command hook not called: %s.%s is blocked", self, self._opening_degree_entity_id.split(".")[0], SERVICE_SET_VALUE)
            return
        _LOGGER.debug(
            "%s - calling the after-valve-command hook: cause=%s percent_open=%s opening_degree=%s closing_degree=%s hvac_mode=%s",
            self,
            cause,
            percent_open,
            opening_degree,
            closing_degree,
            self._thermostat.vtherm_hvac_mode,
        )
        await self._thermostat.external_manager.async_after_valve_command(
            ValveCommand(
                climate_entity_id=self._climate_underlying.entity_id,
                opening_degree_entity_id=self._opening_degree_entity_id,
                closing_degree_entity_id=self._closing_degree_entity_id if self.has_closing_degree_entity else None,
                percent_open=int(percent_open or 0),
                opening_degree=opening_degree,
                closing_degree=closing_degree,
                hvac_mode=str(self._thermostat.vtherm_hvac_mode),
                cause=cause,
                requested_opening_degree=requested_opening_degree,
                written_by_plugin=written_by_plugin,
            )
        )

    @property
    def climate_entity_id(self) -> str:
        """The entity id of the climate driven by this valve regulation"""
        return self._climate_underlying.entity_id

    @property
    def climate_hvac_mode(self) -> VThermHvacMode | None:
        """Return the HVAC mode of the climate paired with this valve."""
        return self._climate_underlying.hvac_mode

    @property
    def opening_degree_entity_id(self) -> str:
        """The offset_calibration_entity_id"""
        return self._opening_degree_entity_id

    @property
    def closing_degree_entity_id(self) -> str:
        """The offset_calibration_entity_id"""
        return self._closing_degree_entity_id

    @property
    def min_opening_degree(self) -> int:
        """The minimum opening degree"""
        return self._min_opening_degree

    @property
    def has_closing_degree_entity(self) -> bool:
        """Return True if the underlying have a closing_degree entity"""
        return self._closing_degree_entity_id is not None

    @property
    def hvac_modes(self) -> list[VThermHvacMode]:
        """Get the hvac_modes"""
        if not self.is_initialized:
            return []
        return [VThermHvacMode_HEAT, VThermHvacMode_SLEEP, VThermHvacMode_OFF]

    @property
    def is_device_active(self):
        """If the opening valve is open. The real opening value is used here. So we need to compare with 100 - max_closing which the max closing value if the valve is closed."""
        val = self.current_valve_opening
        return val > (100 - self._max_closing_degree) if isinstance(val, (int, float)) else False

    @property
    def should_device_be_active(self):
        """If the opening valve is open. The real opening value is used here. So we need to compare with 100 - max_closing which the max closing value if the valve is closed."""
        # return value > (100 - self._max_closing_degree) # TODO why this ?
        return self.hvac_mode not in [VThermHvacMode_OFF] and self._percent_open > self._opening_threshold if isinstance(self._percent_open, (int, float)) else False

    @property
    def hvac_action(self) -> HVACAction:
        """Calculate a hvac_action"""
        if (value := self.last_sent_opening_value) is None:
            return HVACAction.OFF

        # Align the behavior with is_device_active
        if self.is_device_active:
            return HVACAction.HEATING
        elif value > 0:
            return HVACAction.IDLE
        else:
            return HVACAction.OFF

    @property
    def valve_entity_ids(self) -> List[str]:
        """get an arrary with all entityd id of the valve"""
        ret = []
        for entity in [
            self.opening_degree_entity_id,
            self.closing_degree_entity_id,
        ]:
            if entity:
                ret.append(entity)
        return ret

    @overrides
    async def turn_off(self):
        """Turn valve off. In that context it means set the valve to the minimum opening degree."""
        _LOGGER.debug("%s - Stopping underlying entity %s", self, self._entity_id)
        self._percent_open = 0
        await self.send_percent_open(cause=ValveCommandCause.TURN_OFF)
        await self._climate_underlying.set_hvac_mode(VThermHvacMode_OFF)

T = TypeVar("T", bound=UnderlyingEntity)
