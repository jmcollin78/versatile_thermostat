"""Feature-manager factory registered with ``vtherm_api``.

The factory is the single entry point the core uses to decide whether a
thermostat gets a follow policy. It applies one gate only — **eligibility** — and
leaves the effective configuration to the manager. The policy only follows
changes when its thermostat has a configured switch and the switch is on.

Eligibility is the thermostat type, read from the runtime entry facts: a
thermostat over a climate. Valve regulation is **not** a reason for exclusion, and
this is deliberate: the core created its follow switch for valve-regulated
thermostats too, so excluding them would remove a capability users have today.

The gate is recomputed on every load, so a thermostat reconfigured into an
ineligible type after its entry was created is not attached.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from vtherm_api.log_collector import get_vtherm_logger

from .const import (
    DATA_FACTORY_REGISTERED,
    DOMAIN,
    MANAGER_NAME,
    THERMOSTAT_TYPE_CLIMATE,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from vtherm_api.interfaces import (
        InterfaceFeatureManager,
        InterfaceThermostatRuntime,
    )

    from .manager import FollowManager

_LOGGER = get_vtherm_logger(__name__)


def thermostat_type(thermostat: "InterfaceThermostatRuntime") -> str | None:
    """Return the thermostat type, read from the runtime entry facts.

    The type is a fact of the thermostat integration entry, never guessed from an
    entity identifier or from a name: a renamed entity keeps its type, and a type
    change is what makes a thermostat lose its policy.
    """
    try:
        entry_infos = thermostat.entry_infos
    except Exception:  # pylint: disable=broad-except
        return None
    if not isinstance(entry_infos, dict):
        return None
    return entry_infos.get("thermostat_type")


def ineligibility_reason(thermostat: "InterfaceThermostatRuntime") -> str | None:
    """Return why a thermostat is ineligible, or ``None`` when it is eligible.

    The single rule is the thermostat type. It is deliberately the only one: a
    runtime that has not finished starting exposes no underlying facts yet, so
    refusing on an empty equipment list would refuse a perfectly valid thermostat
    until its first cycle, and the core would have to re-evaluate it later. The
    type is a fact of the entry, stable from the first setup.
    """
    if thermostat_type(thermostat) != THERMOSTAT_TYPE_CLIMATE:
        return "not_over_climate"
    return None


class FollowManagerFactory:
    """Create one follow policy per eligible thermostat."""

    def __init__(self, hass: "HomeAssistant") -> None:
        self._hass = hass

    @property
    def name(self) -> str:
        """Return the stable feature-manager identifier."""
        return MANAGER_NAME

    def supports(self, thermostat: "InterfaceThermostatRuntime") -> bool:
        """Return whether the plugin attaches to this thermostat."""
        reason = ineligibility_reason(thermostat)
        if reason is not None:
            _LOGGER.debug(
                "%s - follow device changes not attached: %s", thermostat.name, reason
            )
            return False
        return True

    def create(
        self, thermostat: "InterfaceThermostatRuntime"
    ) -> "InterfaceFeatureManager":
        """Create a policy bound to the runtime thermostat."""
        from .manager import FollowManager

        return FollowManager(thermostat, self._hass)


def register_factory(hass: "HomeAssistant") -> None:
    """Register the factory once, idempotently.

    Registration is skipped when a factory of the same name is already in the
    shared registry: that registry outlives the unload of this integration, so an
    unconditional ``register_feature_manager`` would overwrite the entry another
    instance (or a previous setup) already put there, and an unload/reload cycle
    would look like a new registration to every thermostat built meanwhile.
    """
    data = hass.data.setdefault(DOMAIN, {})
    if data.get(DATA_FACTORY_REGISTERED):
        return

    from vtherm_api import VThermAPI

    api = VThermAPI.get_vtherm_api(hass)
    if api is None:  # pragma: no cover - the dependency is declared in the manifest
        _LOGGER.warning(
            "Follow device changes factory not registered: the VTherm API is unavailable"
        )
        return

    if api.get_feature_manager(MANAGER_NAME) is None:
        api.register_feature_manager(FollowManagerFactory(hass))
    data[DATA_FACTORY_REGISTERED] = True
    _LOGGER.info(
        "Follow device changes factory registered under the stable name '%s'",
        MANAGER_NAME,
    )


def unregister_factory(hass: "HomeAssistant") -> None:
    """Remove the factory from the shared registry, so a reload re-registers it."""
    from vtherm_api import VThermAPI

    api = VThermAPI.get_vtherm_api(hass)
    if api is not None:
        api.unregister_feature_manager(MANAGER_NAME)
    hass.data.setdefault(DOMAIN, {})[DATA_FACTORY_REGISTERED] = False


def has_factory(hass: "HomeAssistant") -> bool:
    """Return whether this integration's factory is registered right now."""
    from vtherm_api import VThermAPI

    api = VThermAPI.get_vtherm_api(hass)
    return api is not None and api.get_feature_manager(MANAGER_NAME) is not None


__all__: list[str] = [
    "FollowManagerFactory",
    "has_factory",
    "ineligibility_reason",
    "register_factory",
    "thermostat_type",
    "unregister_factory",
]
