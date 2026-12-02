"""Shared behaviour of the per-thermostat entities.

Only one entity exists today — the follow switch — but the concerns it carries are
shared and belong here rather than in the platform:

* **attachment** to the device of the thermostat, resolved from the registry so
  that renaming the thermostat or its device follows without touching anything;
* the **restore cascade**, which is the reason the switch can adopt the history of
  the core switch for free: stored extra data, then a programmatic seed of the
  dedicated entry, then the last state recorded for the adopted identifier, then
  the off default;
* the **identity** of the entity, built from the thermostat unique id so that no
  name participates in it.

The cascade order is fixed by the ``follow-activation`` spec: a fresh switch is
off, a switch that adopted an identifier restores the state recorded for it, and a
stored value always wins over a seed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from vtherm_api.log_collector import get_vtherm_logger

from .const import (
    DOMAIN,
    ENTITY_SWITCH_SUFFIX,
    PLATFORM_SWITCH,
)
from .config_store import get_dedicated_entry
from .registry import switch_unique_id, thermostat_device

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = get_vtherm_logger(__name__)

#: Key of the stored restore payload's version. It guards against reading a
#: payload left by a different shape of this entity.
_STATE_VERSION_KEY = f"{DOMAIN}_state_version"

#: Version of the restore payload written today.
_STATE_VERSION = 1

#: Key a dedicated entry may use to seed the switch programmatically. It is not a
#: declared setting (:data:`const.CONFIG_FIELDS` never lists it), so the forms and
#: the WebSocket write path cannot set it: it exists so the restore cascade has a
#: real seed step without inventing a user-facing setting.
CONF_ENABLED_SEED = "enabled_seed"


@dataclass
class SwitchRestoreData(ExtraStoredData):
    """Persisted on/off choice of one switch.

    The version key distinguishes this payload from an obsolete restore cache of
    an older shape: a payload without the expected version is ignored rather than
    interpreted.
    """

    value: bool

    def as_dict(self) -> dict[str, Any]:
        """Return the payload Home Assistant stores."""
        return {_STATE_VERSION_KEY: _STATE_VERSION, "value": self.value}


class FollowDeviceChangesEntity(RestoreEntity):
    """A restorable entity attached to the device of its thermostat.

    Subclasses declare the platform they belong to (:attr:`_platform`) and the
    value type they carry; the identity, the device attachment and the restore
    cascade are provided here once.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False

    #: Platform of the entity, used to build its stable unique id.
    _platform: str = PLATFORM_SWITCH

    def __init__(self, hass: "HomeAssistant", vtherm_uid: str, entry_id: str) -> None:
        self._vtherm_uid = vtherm_uid
        self._entry_id = entry_id
        self._attr_unique_id = switch_unique_id(vtherm_uid)
        self._attr_translation_key = ENTITY_SWITCH_SUFFIX
        # DeviceInfo would create a device owned by the plugin config entry.
        self.device_entry = thermostat_device(hass, vtherm_uid)
        self._value: bool | None = None

    # -- identity -----------------------------------------------------------

    @property
    def vtherm_uid(self) -> str:
        """Return the unique id of the thermostat this entity serves."""
        return self._vtherm_uid

    # -- restore ------------------------------------------------------------

    async def async_added_to_hass(self) -> None:
        """Restore the value, then publish it.

        The cascade is evaluated once, on add: a stored value wins over a seed,
        and a seed wins over the last state of the adopted identifier. A switch
        with no history at all ends up off.
        """
        await super().async_added_to_hass()
        self._value = await self._async_restore_value()
        self._apply_value(self._value)
        self.async_write_ha_state()

    async def _async_restore_value(self) -> bool:
        """Return the value to start with, following the restore cascade."""
        stored = await self._async_stored_value()
        if stored is not None:
            return stored
        seeded = self._seed_value()
        if seeded is not None:
            return seeded
        last = await self.async_get_last_state()
        if last is not None:
            decoded = self._decode_last_state(last.state)
            if decoded is not None:
                return decoded
        return False

    async def _async_stored_value(self) -> bool | None:
        """Return the stored value, or ``None`` when there is none usable."""
        extra = await self.async_get_last_extra_data()
        if extra is None:
            return None
        data = extra.as_dict()
        if data.get(_STATE_VERSION_KEY) != _STATE_VERSION:
            return None
        value = data.get("value")
        return value if isinstance(value, bool) else None

    def _seed_value(self) -> bool | None:
        """Return the programmatic seed of the dedicated entry, when it has one.

        A dedicated entry carries values only, by design; the seed is therefore
        usually absent, and the cascade simply moves on.
        """
        if self.hass is None:
            return None
        entry = get_dedicated_entry(self.hass, self._vtherm_uid)
        if entry is None:
            return None
        value = entry.data.get(CONF_ENABLED_SEED)
        return value if isinstance(value, bool) else None

    @staticmethod
    def _decode_last_state(raw: str) -> bool | None:
        """Turn a restored Home Assistant state into a switch value."""
        if raw == "on":
            return True
        if raw == "off":
            return False
        return None

    # -- publication --------------------------------------------------------

    @property
    def extra_restore_state_data(self) -> ExtraStoredData | None:
        """Return the payload to persist, or ``None`` before a value exists."""
        if self._value is None:
            return None
        return SwitchRestoreData(self._value)

    @callback
    def _apply_value(self, value: bool) -> None:
        """Apply a restored value, without sending anything anywhere."""
        self._value = value

    @callback
    def _publish(self) -> None:
        """Write the state, when the entity is fully added."""
        if self.hass is not None and self.entity_id:
            self.async_write_ha_state()
