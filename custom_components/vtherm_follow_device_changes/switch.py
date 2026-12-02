"""The follow switch of every eligible thermostat.

One switch per configured thermostat, attached to the thermostat
device. It is the **gate** of the policy: it decides whether the policy acts on a
thermostat, and it never carries a setting. Turning it off stops the policy and
discards a pending decision; it does not touch the stored configuration, so turning
it back on resumes with exactly the values that were in force.

The switch does not own any decision logic: it reports its own state and forwards
the transition to the manager, which is the only object allowed to hold a pending
candidate.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from vtherm_api.log_collector import get_vtherm_logger

from .const import PLATFORM_SWITCH
from .entity import FollowDeviceChangesEntity
from .registry import (
    get_manager,
    register_callback,
    unregister_callback,
)

if TYPE_CHECKING:
    from .manager import FollowManager

_LOGGER = get_vtherm_logger(__name__)

#: Icon of the switch. It repeats the core feature's icon so that a user who
#: adopted the historical entity recognises it.
_ICON = "mdi:content-copy"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Publish the platform callback for the per-thermostat reconciliation."""
    register_callback(hass, PLATFORM_SWITCH, entry.entry_id, async_add_entities)
    entry.async_on_unload(
        lambda: unregister_callback(hass, PLATFORM_SWITCH, entry.entry_id)
    )


class FollowDeviceChangesSwitch(FollowDeviceChangesEntity, SwitchEntity):
    """Enable or suspend following the device changes of one thermostat."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = _ICON
    _platform = PLATFORM_SWITCH

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, vtherm_uid: str
    ) -> None:
        super().__init__(hass, vtherm_uid, entry.entry_id)

    # -- state --------------------------------------------------------------

    @property
    def is_on(self) -> bool:
        """Return the effective activation state, ``False`` before a restore."""
        return bool(self._value)

    # -- transitions --------------------------------------------------------

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the policy of this thermostat."""
        del kwargs
        await self._async_set_enabled(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Suspend the policy and discard whatever it was about to decide."""
        del kwargs
        await self._async_set_enabled(False)

    async def _async_set_enabled(self, enabled: bool) -> None:
        """Store the new value, then report the transition to the policy.

        The order matters: the state is written first so that a policy which reads
        the gate during the notification sees the new value, and an exception in
        the policy cannot leave the switch displaying a value it did not accept.
        """
        self._value = enabled
        self.async_write_ha_state()
        manager = self._manager()
        if manager is None:
            return
        notify: Any = getattr(manager, "async_on_enabled_changed", None)
        if not callable(notify):
            return
        try:
            result = notify(enabled)
            if inspect.isawaitable(result):
                await result
        except Exception:  # pylint: disable=broad-except
            # The gate is the user's intent, not a policy decision: a failing
            # policy must not make the switch look broken or revert the value.
            _LOGGER.exception(
                "%s: the follow policy failed while being %s",
                self.entity_id,
                "enabled" if enabled else "disabled",
            )

    # -- policy -------------------------------------------------------------

    def _manager(self) -> "FollowManager | None":
        """Return the live policy of this thermostat, when it is attached."""
        if self.hass is None:
            return None
        return get_manager(self.hass, self._vtherm_uid)
